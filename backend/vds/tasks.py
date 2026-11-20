"""Training queue: the API creates an MLflow run and publishes vds.train; a Celery worker trains it.

Worker (from backend/):
    MLFLOW_TRACKING_URI=http://localhost:5001 .venv/bin/celery -A vds.tasks worker -Q training --concurrency=1
"""
import os

from celery import Celery
from mlflow import MlflowClient

from vds.config import load_config

EXPERIMENT = "vds"

celery_app = Celery("vds", broker=os.environ.get("CELERY_BROKER_URL", "redis://localhost:6379/0"))
celery_app.conf.update(
    task_acks_late=True,  # a job whose worker died is delivered again (it reuses the same run id)
    worker_max_tasks_per_child=1,  # FLAML's memory is freed after every job
    worker_prefetch_multiplier=1,
    broker_connection_timeout=2,
    task_publish_retry=False,  # Redis down: fail the approval request fast instead of hanging it
    task_routes={"vds.train": {"queue": "training"}},
)


@celery_app.task(name="vds.train", time_limit=1800)
def train(config_path: str, run_id: str) -> str:
    from vds.train import run  # lazy: FLAML is heavy, the API only needs enqueue/status

    config = load_config(config_path)
    config.run_id = run_id
    return run(config)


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
