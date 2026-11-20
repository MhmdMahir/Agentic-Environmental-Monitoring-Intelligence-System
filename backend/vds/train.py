"""VDS training script: config -> registered candidate model in MLflow.

Run from backend/:  python -m vds.train --config vds/configs/occupancy_classification.json
Tracking server comes from MLFLOW_TRACKING_URI (dev: http://localhost:5001).

Inference with the registered Pipeline takes raw rows with the same columns as training
(time column + features, plus the target column for forecast models).
Forecast models: pass a contiguous window of raw history ending at t, at least 15 rows long
(the largest lag/window). The prediction for the last row is the target value at t + horizon.
Earlier rows with too little history get median-filled lags, so ignore their predictions.
"""
import argparse
import os
import tempfile

import mlflow
import mlflow.sklearn
import pandas as pd
from feature_engine.datetime import DatetimeFeatures
from feature_engine.encoding import OneHotEncoder
from feature_engine.imputation import CategoricalImputer, MeanMedianImputer
from feature_engine.selection import DropFeatures
from feature_engine.timeseries.forecasting import LagFeatures, WindowFeatures
from flaml import AutoML
from sklearn.metrics import accuracy_score, f1_score, mean_absolute_error, root_mean_squared_error
from sklearn.pipeline import Pipeline

from mlflow import MlflowClient
from mlflow.models import infer_signature

from vds.config import Config, load_config


def extract(config: Config) -> pd.DataFrame:
    s = config.source
    df = pd.read_csv(s.path, usecols=[s.time_column, *config.features, config.target])
    df[s.time_column] = pd.to_datetime(df[s.time_column])
    if s.time_range:
        df = df[df[s.time_column].between(s.time_range.start, s.time_range.end)]
    if df.empty:
        raise ValueError(f"no rows in {s.path} for time_range {s.time_range}")
    df = df.sort_values(s.time_column).reset_index(drop=True)
    return df[[s.time_column, *config.features, config.target]]


def split(df: pd.DataFrame, config: Config) -> tuple[pd.DataFrame, pd.DataFrame]:
    n_test = round(len(df) * config.split.test_ratio)
    gap = config.horizon if config.task == "forecast" else 0
    return df.iloc[: len(df) - n_test - gap], df.iloc[len(df) - n_test:]

HISTORY = 15  # rows of past target values the forecast features need (largest lag / window)


def make_xy(df: pd.DataFrame, config: Config) -> tuple[pd.DataFrame, pd.Series]:
    t = config.source.time_column
    if config.task != "forecast":
        return df[[t, *config.features]], df[config.target]
    y = df[config.target].shift(-config.horizon)
    keep = y.notna()
    return df.loc[keep, [t, *config.features, config.target]], y[keep]


def build_preprocessor(config: Config, X: pd.DataFrame) -> list[tuple[str, object]]:
    """Unfitted steps, picked from the task and X's dtypes."""
    t = config.source.time_column
    if config.task == "forecast":
        steps = [
            ("lags", LagFeatures(variables=[config.target], periods=[1, 5, HISTORY], missing_values="ignore")),
            ("windows", WindowFeatures(variables=[config.target], window=[HISTORY], functions=["mean", "std"],
                                       missing_values="ignore")),
            ("datetime", DatetimeFeatures(variables=[t], features_to_extract=["hour", "day_of_week"],
                                          drop_original=True)),
        ]
    else:
        steps = [("drop_time", DropFeatures([t]))]
    categorical = [c for c in config.features if not pd.api.types.is_numeric_dtype(X[c])]
    if categorical:
        steps += [
            ("cat_impute", CategoricalImputer(variables=categorical, imputation_method="frequent")),
            ("onehot", OneHotEncoder(variables=categorical, ignore_format=True)),
        ]
    # Last: fill every numeric NaN (sensor dropouts, lag history at the start) with train medians.
    # A Pipeline cannot drop rows at predict time, so imputing is the only option.
    steps.append(("impute", MeanMedianImputer(imputation_method="median")))
    return steps


def train_tune(X: pd.DataFrame, y: pd.Series, config: Config, trials_log: str | None = None) -> Pipeline:
    """trials_log: path where FLAML writes one JSON line per trial (estimator, config, validation_loss)."""
    steps = build_preprocessor(config, X)
    Xt = Pipeline(steps).fit_transform(X)  # fit on train only
    automl = AutoML()
    automl.fit(
        Xt, y,
        task="classification" if config.task == "classification" else "regression",
        metric=config.metric,
        time_budget=config.training.time_budget_s,
        estimator_list=config.training.estimator_list or "auto",
        split_type="time",  # FLAML's own validation split shuffles otherwise
        mlflow_logging=False,  # we log the run ourselves
        verbose=0,
        **({"log_file_name": trials_log, "log_type": "all"} if trials_log else {}),
    )
    if automl.model is None:
        raise RuntimeError("no model trained within time budget")
    return Pipeline(steps + [("model", automl)])


def log_search(automl: AutoML) -> None:
    """Record what FLAML's hyperparameter search picked, and how it validated."""
    mlflow.log_params({
        "eval_method": automl._state.eval_method,  # "cv" (time-ordered folds) or "holdout"; FLAML has no public getter
        "best_estimator": automl.best_estimator,
        **{f"best.{k}": v for k, v in automl.best_config.items()},
    })
    mlflow.log_metric("best_val_loss", automl.best_loss)


METRICS = {
    "classification": {"macro_f1": lambda a, p: f1_score(a, p, average="macro"), "accuracy": accuracy_score},
    "regression": {"rmse": root_mean_squared_error, "mae": mean_absolute_error},
}
HIGHER_IS_BETTER = {"macro_f1", "accuracy"}


def evaluate(pipe, X_test: pd.DataFrame, y_test: pd.Series, y_train: pd.Series,
             config: Config) -> tuple[dict, pd.DataFrame]:
    # X_test may start with extra history rows (forecast lags); score only the last len(y_test).
    pred = pd.Series(pipe.predict(X_test)[-len(y_test):], index=y_test.index)
    X_test = X_test.iloc[-len(y_test):]
    if config.task == "classification":
        base = pd.Series(y_train.mode()[0], index=y_test.index)
    elif config.task == "regression":
        base = pd.Series(y_train.mean(), index=y_test.index)
    else:  # forecast: "nothing changes", the value at t
        base = pd.Series(X_test[config.target].to_numpy(), index=y_test.index)

    fns = METRICS["classification" if config.task == "classification" else "regression"]
    model = {k: float(f(y_test, pred)) for k, f in fns.items()}
    baseline = {k: float(f(y_test, base)) for k, f in fns.items()}

    m = config.metric
    better = model[m] > baseline[m] if m in HIGHER_IS_BETTER else model[m] < baseline[m]
    if config.task == "classification":
        in_range = True
    else:
        lo, hi = y_train.min(), y_train.max()
        pad = 0.5 * (hi - lo)
        in_range = bool(pred.between(lo - pad, hi + pad).all())
    thresholds_ok = all(
        name in model and (b.min is None or model[name] >= b.min) and (b.max is None or model[name] <= b.max)
        for name, b in config.evaluation.thresholds.items()
    )
    checks = {"no_nan_predictions": bool(pred.notna().all()), "beats_baseline": bool(better),
              "within_range": in_range, "thresholds": thresholds_ok}
    summary = {"metric": m, "model": model, "baseline": baseline, "checks": checks,
               "verdict": "pass" if all(checks.values()) else "fail"}
    backtest = pd.DataFrame({"time": X_test[config.source.time_column].to_numpy(), "actual": y_test.to_numpy(),
                             "predicted": pred.to_numpy(), "baseline": base.to_numpy()})
    return summary, backtest


def register(pipe: Pipeline, X_sample: pd.DataFrame, summary: dict, config: Config) -> str:
    info = mlflow.sklearn.log_model(
        pipe, name="model", registered_model_name=config.model_name,
        signature=infer_signature(X_sample, pipe.predict(X_sample)),
        # skops can't serialize FLAML's AutoML. cloudpickle runs code on load,
        # so only load models from our own MLflow server.
        serialization_format="cloudpickle",
    )
    version = str(info.registered_model_version)
    client = MlflowClient()
    client.set_model_version_tag(config.model_name, version, "status", "pending_review")
    client.set_model_version_tag(config.model_name, version, "verdict", summary["verdict"])
    return version


def run(config: Config) -> str:
    """Run every stage inside one MLflow run; returns the run id."""
    kw = {"run_id": config.run_id} if config.run_id else {"run_name": config.model_name}
    with mlflow.start_run(**kw) as active:
        stage = lambda s: mlflow.set_tag("stage", s)  # noqa: E731
        try:
            mlflow.set_tags({f"vds.{k}": v for k, v in config.meta.model_dump().items()})
            mlflow.log_dict(config.model_dump(mode="json"), "config.json")
            stage("extracting")
            df = extract(config)
            stage("splitting")
            train, test = split(df, config)
            X_train, y_train = make_xy(train, config)
            X_test, y_test = make_xy(test, config)
            if config.task == "forecast":  # give the first test rows their real lag history
                X_test = make_xy(df.loc[test.index[0] - HISTORY:], config)[0]
            stage("preprocessing")  # fitted inside train_tune, before FLAML sees the data
            stage("training")
            with tempfile.TemporaryDirectory() as tmp:
                trials = os.path.join(tmp, "trials.jsonl")
                pipe = train_tune(X_train, y_train, config, trials_log=trials)
                mlflow.log_artifact(trials)
            log_search(pipe.named_steps["model"])
            stage("evaluating")
            summary, backtest = evaluate(pipe, X_test, y_test, y_train, config)
            mlflow.log_metrics(summary["model"])
            mlflow.log_metrics({f"baseline_{k}": v for k, v in summary["baseline"].items()})
            mlflow.log_dict(summary, "evaluation.json")
            mlflow.set_tag("verdict", summary["verdict"])  # on the run too, so status reads need no download
            mlflow.log_text(backtest.to_csv(index=False), "backtest.csv")
            stage("registering")
            register(pipe, X_train.head(5), summary, config)
            stage("done")
        except Exception as e:
            mlflow.set_tag("error", f"{type(e).__name__}: {e}")
            raise
        return active.info.run_id


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Train a VDS candidate model from a config file.")
    p.add_argument("--config", required=True)
    print(run(load_config(p.parse_args(argv).config)))


if __name__ == "__main__":
    main()
