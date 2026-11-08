import mlflow
import pandas as pd
import pytest
from mlflow import MlflowClient
from vds_fixture import make_csv

from vds.config import Config, load_config
from vds.train import evaluate, extract, make_xy, run, split, train_tune

TARGET = {"regression": "CO2", "classification": "Occupancy", "forecast": "Temperature"}


def cfg(path, task, horizon=None, **overrides):
    target = TARGET[task]
    return Config(**{
        "model_name": f"test-{task}", "task": task,
        "source": {"path": str(path), "time_column": "date", "time_range": overrides.pop("time_range", None)},
        "target": target, "features": [f for f in ["Temperature", "Humidity"] if f != target],
        "horizon": horizon, "training": {"time_budget_s": 5}, **overrides,
    })


def test_extract_sorts_by_time(tmp_path):
    p = make_csv(tmp_path / "d.csv")
    pd.read_csv(p).sample(frac=1, random_state=0).to_csv(p, index=False)
    out = extract(cfg(p, "regression"))
    assert out["date"].is_monotonic_increasing
    assert list(out.columns) == ["date", "Temperature", "Humidity", "CO2"]


def test_extract_empty_raises(tmp_path):
    c = cfg(make_csv(tmp_path / "d.csv"), "regression", time_range={"start": "1990-01-01", "end": "1990-01-02"})
    with pytest.raises(ValueError, match="no rows"):
        extract(c)


def test_split_is_time_ordered(tmp_path):
    c = cfg(make_csv(tmp_path / "d.csv"), "regression")
    tr, te = split(extract(c), c)
    assert len(te) == 120 and len(tr) == 480
    assert tr["date"].max() < te["date"].min()


def test_split_forecast_gap(tmp_path):
    c = cfg(make_csv(tmp_path / "d.csv"), "forecast", horizon=15)
    tr, te = split(extract(c), c)
    assert len(tr) + len(te) == 600 - 15


@pytest.mark.parametrize("task", ["classification", "regression", "forecast"])
def test_train_tune_returns_predicting_pipeline(tmp_path, task):
    c = cfg(make_csv(tmp_path / "d.csv"), task, horizon=15 if task == "forecast" else None)
    tr, te = split(extract(c), c)
    pipe = train_tune(*make_xy(tr, c), c)
    X_te = make_xy(te, c)[0]
    pred = pipe.predict(X_te)
    assert len(pred) == len(X_te) and not pd.isna(pred).any()


def test_pipeline_handles_nan_features(tmp_path):
    c = cfg(make_csv(tmp_path / "d.csv"), "regression")
    tr, te = split(extract(c), c)
    pipe = train_tune(*make_xy(tr, c), c)
    X_te = make_xy(te, c)[0].copy()
    X_te.loc[X_te.index[:10], "Humidity"] = None
    assert not pd.isna(pipe.predict(X_te)).any()


class Fixed:
    """Stub pipeline that returns preset predictions."""
    def __init__(self, pred):
        self.pred = pred

    def predict(self, X):
        return pd.Series(self.pred).to_numpy()


def _eval_data(task):
    dates = pd.date_range("2015-02-04", periods=10, freq="1min")
    if task == "classification":
        y_train = pd.Series([0, 0, 0, 1, 1, 0, 0, 1, 0, 0])
        y_test = pd.Series([0] * 10)
    else:
        y_train = pd.Series(range(10), dtype=float)
        y_test = pd.Series([2.0, 8.0] * 5)
    X_test = pd.DataFrame({"date": dates, "Humidity": 27.0, TARGET[task]: y_test.to_numpy()})
    return X_test, y_test, y_train


def test_evaluate_regression_verdict(tmp_path):
    X, y, y_tr = _eval_data("regression")
    s, bt = evaluate(Fixed(y), X, y, y_tr, cfg(tmp_path / "d.csv", "regression"))
    assert s["verdict"] == "pass" and s["model"]["rmse"] == 0 and s["baseline"]["rmse"] > 0
    assert list(bt.columns) == ["time", "actual", "predicted", "baseline"] and len(bt) == 10


def test_evaluate_fails_when_not_beating_baseline(tmp_path):
    X, y, y_tr = _eval_data("regression")
    s, _ = evaluate(Fixed([y_tr.mean()] * 10), X, y, y_tr, cfg(tmp_path / "d.csv", "regression"))
    assert s["checks"]["beats_baseline"] is False and s["verdict"] == "fail"


def test_evaluate_threshold_violation(tmp_path):
    X, y, y_tr = _eval_data("regression")
    c = cfg(tmp_path / "d.csv", "regression", evaluation={"thresholds": {"rmse": {"max": -1}}})
    s, _ = evaluate(Fixed(y), X, y, y_tr, c)
    assert s["checks"]["thresholds"] is False and s["verdict"] == "fail"


def test_evaluate_out_of_range_prediction(tmp_path):
    X, y, y_tr = _eval_data("regression")
    s, _ = evaluate(Fixed([1000.0] * 10), X, y, y_tr, cfg(tmp_path / "d.csv", "regression"))
    assert s["checks"]["within_range"] is False


def test_evaluate_single_class_test_set(tmp_path):
    X, y, y_tr = _eval_data("classification")
    s, _ = evaluate(Fixed(y), X, y, y_tr, cfg(tmp_path / "d.csv", "classification"))
    assert 0 <= s["model"]["macro_f1"] <= 1 and s["checks"]["within_range"] is True


def test_evaluate_forecast_baseline_is_last_value(tmp_path):
    X, y, y_tr = _eval_data("forecast")
    s, bt = evaluate(Fixed(y), X, y, y_tr, cfg(tmp_path / "d.csv", "forecast", horizon=1))
    assert (bt["baseline"] == X["Temperature"]).all() and s["baseline"]["rmse"] == 0


@pytest.fixture
def mlflow_tmp(tmp_path, monkeypatch):
    uri = f"sqlite:///{tmp_path}/mlflow.db"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    mlflow.set_tracking_uri(uri)
    # sqlite store defaults artifacts to ./mlruns in the cwd; keep them in tmp_path instead
    mlflow.set_experiment(experiment_id=mlflow.create_experiment("vds-test", artifact_location=tmp_path.as_uri()))
    yield uri


@pytest.mark.parametrize("name", ["classification", "regression", "forecast"])
def test_run_end_to_end(tmp_path, mlflow_tmp, name):
    c = load_config(f"vds/configs/occupancy_{name}.json")
    c = c.model_copy(update={
        "source": c.source.model_copy(update={"path": str(make_csv(tmp_path / "d.csv"))}),
        "training": c.training.model_copy(update={"time_budget_s": 5}),
    })
    run_id = run(c)
    client = MlflowClient()
    r = client.get_run(run_id)
    assert r.info.status == "FINISHED" and r.data.tags["stage"] == "done"
    assert {"evaluation.json", "backtest.csv", "config.json", "trials.jsonl"} <= {
        a.path for a in client.list_artifacts(run_id)}
    assert r.data.params["eval_method"] in {"cv", "holdout"} and r.data.params["best_estimator"]
    assert "best_val_loss" in r.data.metrics
    trials = open(client.download_artifacts(run_id, "trials.jsonl")).read().splitlines()
    assert len(trials) >= 1
    v = client.search_model_versions(f"name='{c.model_name}'")[0]
    assert v.tags["status"] == "pending_review" and v.tags["verdict"] in {"pass", "fail"}
    pipe = mlflow.sklearn.load_model(f"models:/{c.model_name}/{v.version}")
    assert not pd.isna(pipe.predict(make_xy(extract(c), c)[0])).any()


def test_run_failure_sets_error_tag(tmp_path, mlflow_tmp):
    with pytest.raises(FileNotFoundError):
        run(cfg(tmp_path / "missing.csv", "regression"))
    r = mlflow.search_runs(search_all_experiments=True, output_format="list")[0]
    assert r.info.status == "FAILED" and "missing.csv" in r.data.tags["error"]


def test_evaluate_forecast_scores_only_rows_with_labels_using_history(tmp_path):
    # X_test carries 5 leading history rows so lags are real; only the last len(y) rows are scored.
    X, y, y_tr = _eval_data("forecast")
    hist = X.iloc[:5].assign(date=X["date"].iloc[0] - pd.Timedelta("5min"))
    X_ctx = pd.concat([hist, X], ignore_index=True)

    class Echo:  # predicts each row's own target value, so preds align with X_ctx rows
        def predict(self, X):
            return X["Temperature"].to_numpy()

    s, bt = evaluate(Echo(), X_ctx, y, y_tr, cfg(tmp_path / "d.csv", "forecast", horizon=1))
    assert len(bt) == 10 and (bt["time"] == X["date"]).all()
    assert (bt["baseline"] == X["Temperature"].to_numpy()).all()
