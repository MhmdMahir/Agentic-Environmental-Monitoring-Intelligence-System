import pandas as pd
import pytest
from vds_fixture import make_csv

from vds.config import Config
from vds.train import extract, make_xy, split, train_tune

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
