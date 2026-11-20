import json
import time

import pytest
from mlflow import MlflowClient
from vds_fixture import make_csv

from vds import tasks


@pytest.fixture(autouse=True)
def vds_experiment(mlflow_tmp, monkeypatch):
    monkeypatch.setattr(tasks, "EXPERIMENT", "vds-test")  # mlflow_tmp made it with a tmp artifact location


def test_train_task_reuses_given_run(tmp_path):
    c = json.load(open("vds/configs/occupancy_forecast.json"))
    c["source"]["path"] = str(make_csv(tmp_path / "d.csv"))
    c["training"]["time_budget_s"] = 5
    path = tmp_path / "c.json"
    path.write_text(json.dumps(c))
    rid = tasks.create_run(c["model_name"])
    assert tasks.train(str(path), rid) == rid
    s = tasks.run_status(rid)
    assert s["status"] == "done" and s["stage"] == "done"
    assert s["error_model"] is not None and s["error_baseline"] is not None and s["verdict"] in {"pass", "fail"}
    client = MlflowClient()
    assert client.get_experiment(client.get_run(rid).info.experiment_id).name == "vds-test"


def test_run_status_mapping():
    rid = tasks.create_run("m")
    assert tasks.run_status(rid)["status"] == "queued"
    MlflowClient().set_tag(rid, "stage", "training")
    assert tasks.run_status(rid)["status"] == "running"
    tasks.fail_run(rid, "boom")
    s = tasks.run_status(rid)
    assert s["status"] == "failed" and s["error"] == "boom"


def test_enqueue_fails_fast_when_broker_down(monkeypatch):
    monkeypatch.setattr(tasks.celery_app.conf, "broker_url", "redis://localhost:1/0")
    t = time.monotonic()
    with pytest.raises(Exception):
        tasks.enqueue("x", "y")
    assert time.monotonic() - t < 10


def test_train_failure_before_training_marks_run_failed(tmp_path):
    rid = tasks.create_run("m")
    with pytest.raises(Exception):
        tasks.train(str(tmp_path / "missing.json"), rid)
    s = tasks.run_status(rid)
    assert s["status"] == "failed" and "missing.json" in s["error"]


def test_train_has_soft_time_limit_below_hard_limit():
    assert tasks.train.soft_time_limit and tasks.train.soft_time_limit < tasks.train.time_limit
