"""Training queue: the API creates an MLflow run and publishes vds.train; a Celery worker trains it.

Worker (from backend/):
    .venv/bin/celery -A vds.tasks worker -Q training --concurrency=1  (reads MLFLOW_TRACKING_URI from backend/.env)
"""
import os
from contextlib import suppress

import mlflow
from celery import Celery
from mlflow import MlflowClient

from src.chatbot.config import chatbot_settings
from vds.config import load_config

# Same source as the API (backend/.env via src/main.py), so the worker writes to the runs the API created.
if chatbot_settings.MLFLOW_TRACKING_URI:
    mlflow.set_tracking_uri(chatbot_settings.MLFLOW_TRACKING_URI)

EXPERIMENT = "vds"

celery_app = Celery("vds", broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"))
celery_app.conf.update(
    task_acks_late=True,  # if the whole worker dies before acking, the job is delivered again (same run id)
    worker_max_tasks_per_child=1,  # FLAML's memory is freed after every job
    worker_prefetch_multiplier=1,
    broker_connection_timeout=2,
    task_publish_retry=False,  # Redis down: fail the approval request fast instead of hanging it
    task_routes={"vds.train": {"queue": "training"}},
)


# soft limit raises inside run(), which marks the run FAILED; the hard kill would leave it "running" forever
@celery_app.task(name="vds.train", soft_time_limit=1700, time_limit=1800)
def train(config_path: str, run_id: str) -> str:
    from vds.train import run  # lazy: FLAML is heavy, the API only needs enqueue/status

    try:
        config = load_config(config_path)
        config.run_id = run_id
        return run(config)
    except Exception as e:  # e.g. a missing config or wrong tracking URI: never leave the card on "queued"
        with suppress(Exception):  # MLflow itself may be the problem; keep the original error
            if MlflowClient().get_run(run_id).info.status == "RUNNING":
                fail_run(run_id, f"{type(e).__name__}: {e}")
        raise


def enqueue(config_path: str, run_id: str) -> None:
    train.delay(config_path, run_id)


def create_run(model_name: str) -> str:
    client = MlflowClient()
    exp = client.get_experiment_by_name(EXPERIMENT)
    exp_id = exp.experiment_id if exp else client.create_experiment(EXPERIMENT)
    return client.create_run(exp_id, run_name=model_name, tags={"stage": "queued"}).info.run_id


def fail_run(run_id: str, error: str) -> None:
    client = MlflowClient()
    client.set_tag(run_id, "error", error)
    client.set_terminated(run_id, "FAILED")


def run_status(run_id: str) -> dict:
    r = MlflowClient().get_run(run_id)
    tags, metrics, st = r.data.tags, r.data.metrics, r.info.status
    status = {"FINISHED": "done", "FAILED": "failed", "KILLED": "failed"}.get(
        st, "queued" if tags.get("stage") == "queued" else "running")
    return {"status": status, "stage": tags.get("stage"), "error": tags.get("error"), "verdict": tags.get("verdict"),
            "error_model": metrics.get("mae"), "error_baseline": metrics.get("baseline_mae")}
