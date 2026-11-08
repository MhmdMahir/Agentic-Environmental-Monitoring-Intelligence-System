"""Training config: the hand-off between the VDS agent's hypothesis and vds.train."""
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

DEFAULT_METRIC = {"classification": "macro_f1", "regression": "rmse", "forecast": "rmse"}
# Metrics vds.train computes per task; config metric and thresholds must name one of these.
METRIC_NAMES = {"classification": {"macro_f1", "accuracy"}, "regression": {"rmse", "mae"},
                "forecast": {"rmse", "mae"}}


class TimeRange(BaseModel):
    start: datetime
    end: datetime


class Source(BaseModel):
    path: str
    time_column: str
    time_range: TimeRange | None = None


class Split(BaseModel):
    test_ratio: float = Field(0.2, gt=0, lt=1)


class Training(BaseModel):
    time_budget_s: int = Field(60, gt=0)
    metric: str | None = None
    estimator_list: list[str] | None = None


class Bound(BaseModel):
    min: float | None = None
    max: float | None = None


class Evaluation(BaseModel):
    thresholds: dict[str, Bound] = {}


class Meta(BaseModel):
    prompt: str = ""
    hypothesis: str = ""
    requested_by: str = ""
    org_id: str = ""


class Config(BaseModel):
    run_id: str | None = None
    model_name: str
    task: Literal["classification", "regression", "forecast"]
    source: Source
    target: str
    features: list[str] = Field(min_length=1)
    horizon: int | None = Field(None, ge=1)
    split: Split = Split()
    training: Training = Training()
    evaluation: Evaluation = Evaluation()
    meta: Meta = Meta()

    @model_validator(mode="after")
    def _check(self):
        if self.task == "forecast" and self.horizon is None:
            raise ValueError("forecast task requires horizon")
        if self.target in self.features:
            raise ValueError("target must not be listed in features")
        allowed = METRIC_NAMES[self.task]
        unknown = ({self.training.metric} - {None}) | set(self.evaluation.thresholds)
        if unknown - allowed:
            raise ValueError(f"unknown metric(s) {sorted(unknown - allowed)} for {self.task}; use {sorted(allowed)}")
        return self

    @property
    def metric(self) -> str:
        return self.training.metric or DEFAULT_METRIC[self.task]


def load_config(path: str | Path) -> Config:
    return Config.model_validate_json(Path(path).read_text())
