"""VDS training script: config -> registered candidate model in MLflow."""
import pandas as pd
from feature_engine.datetime import DatetimeFeatures
from feature_engine.encoding import OneHotEncoder
from feature_engine.imputation import CategoricalImputer, MeanMedianImputer
from feature_engine.selection import DropFeatures
from feature_engine.timeseries.forecasting import LagFeatures, WindowFeatures
from flaml import AutoML
from sklearn.metrics import accuracy_score, f1_score, mean_absolute_error, root_mean_squared_error
from sklearn.pipeline import Pipeline

from vds.config import Config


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
            ("lags", LagFeatures(variables=[config.target], periods=[1, 5, 15], missing_values="ignore")),
            ("windows", WindowFeatures(variables=[config.target], window=[15], functions=["mean", "std"],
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


def train_tune(X: pd.DataFrame, y: pd.Series, config: Config) -> Pipeline:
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
    )
    if automl.model is None:
        raise RuntimeError("no model trained within time budget")
    return Pipeline(steps + [("model", automl)])


METRICS = {
    "classification": {"macro_f1": lambda a, p: f1_score(a, p, average="macro"), "accuracy": accuracy_score},
    "regression": {"rmse": root_mean_squared_error, "mae": mean_absolute_error},
}
HIGHER_IS_BETTER = {"macro_f1", "accuracy"}


def evaluate(pipe, X_test: pd.DataFrame, y_test: pd.Series, y_train: pd.Series,
             config: Config) -> tuple[dict, pd.DataFrame]:
    pred = pd.Series(pipe.predict(X_test), index=y_test.index)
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
