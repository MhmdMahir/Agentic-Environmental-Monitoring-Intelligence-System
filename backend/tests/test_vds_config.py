import pydantic
import pytest

from vds.config import Config, load_config

BASE = {"model_name": "m", "task": "regression", "source": {"path": "x.csv", "time_column": "date"},
        "target": "CO2", "features": ["Temperature"]}


def test_minimal_config_gets_defaults():
    c = Config(**BASE)
    assert c.split.test_ratio == 0.2 and c.training.time_budget_s == 60 and c.metric == "rmse"


def test_classification_default_metric():
    assert Config(**{**BASE, "task": "classification"}).metric == "macro_f1"


def test_forecast_requires_horizon():
    with pytest.raises(pydantic.ValidationError):
        Config(**{**BASE, "task": "forecast"})


def test_target_not_in_features():
    with pytest.raises(pydantic.ValidationError):
        Config(**{**BASE, "features": ["CO2"]})


@pytest.mark.parametrize("name", ["classification", "regression", "forecast"])
def test_example_configs_load(name):
    load_config(f"vds/configs/occupancy_{name}.json")


def test_unknown_metric_rejected():
    with pytest.raises(pydantic.ValidationError):
        Config(**{**BASE, "training": {"metric": "r2"}})


def test_unknown_threshold_metric_rejected():
    with pytest.raises(pydantic.ValidationError):
        Config(**{**BASE, "evaluation": {"thresholds": {"macro_f1": {"min": 0.5}}}})
