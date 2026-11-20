"""Training queue: the API creates an MLflow run and publishes vds.train; a Celery worker trains it.

Worker (from backend/):
    .venv/bin/celery -A vds.tasks worker -Q training --concurrency=1  (reads MLFLOW_TRACKING_URI from backend/.env)
"""
import os
import threading
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import mlflow
from celery import Celery
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

from src.chatbot.config import chatbot_settings
from vds.config import load_config

# Same source as the API (backend/.env via src/main.py), so the worker writes to the runs the API created.
if chatbot_settings.MLFLOW_TRACKING_URI:
    mlflow.set_tracking_uri(chatbot_settings.MLFLOW_TRACKING_URI)

EXPERIMENT = "vds"
REPO = Path(__file__).resolve().parents[2]  # repo root as this process sees it (in Docker: the /app mount)


def _here(path: str, api_repo: str | None) -> str:
    """Rewrite a path from the API's repo to this process's repo (differs when the worker runs in Docker)."""
    if api_repo and Path(path).is_relative_to(api_repo):
        return str(REPO / Path(path).relative_to(api_repo))
    return path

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
def train(config_path: str, run_id: str, api_repo: str | None = None) -> str:
    from vds.train import run  # lazy: FLAML is heavy, the API only needs enqueue/status

    try:
        config = load_config(_here(config_path, api_repo))
        config.source.path = _here(config.source.path, api_repo)
        config.run_id = run_id
        return run(config)
    except Exception as e:  # e.g. a missing config or wrong tracking URI: never leave the card on "queued"
        with suppress(Exception):  # MLflow itself may be the problem; keep the original error
            if MlflowClient().get_run(run_id).info.status == "RUNNING":
                fail_run(run_id, f"{type(e).__name__}: {e}")
        raise


def enqueue(config_path: str, run_id: str) -> None:
    train.delay(config_path, run_id, str(REPO))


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


def _version_row(client: MlflowClient, v) -> dict:
    row = {"name": v.name, "version": str(v.version), "status": v.tags.get("status"), "verdict": v.tags.get("verdict"),
           "reviewed_by": v.tags.get("reviewed_by"), "reviewed_at": v.tags.get("reviewed_at"),
           "created_at": datetime.fromtimestamp(v.creation_timestamp / 1000, UTC).isoformat(), "run_id": v.run_id,
           "experiment_id": None, "error_model": None, "error_baseline": None, "question": None}
    with suppress(Exception):  # a deleted run, or a model registered outside VDS: list it without run details
        r = client.get_run(v.run_id)
        row |= {"experiment_id": r.info.experiment_id, "error_model": r.data.metrics.get("mae"),
                "error_baseline": r.data.metrics.get("baseline_mae"), "question": r.data.tags.get("vds.prompt")}
    return row


def list_versions() -> list[dict]:
    """Every version of every registered model, newest first."""
    client = MlflowClient()
    # ponytail: one get_run per version, one search capped at 10k versions; paginate / cache if the registry grows
    versions = list(client.search_model_versions(max_results=10000))  # unfiltered: names may contain quotes
    versions.sort(key=lambda v: v.creation_timestamp, reverse=True)
    return [_version_row(client, v) for v in versions]


def review_version(name: str, version: str, decision: Literal["approved", "rejected"], reviewer: str) -> dict:
    """Record a review decision. Approving puts the model's previously approved version back to pending."""
    with _review_lock:
        return _review(MlflowClient(), name, version, decision, reviewer)


# ponytail: one lock per API process; two API processes would need a Postgres advisory lock instead
_review_lock = threading.Lock()


def _review(client: MlflowClient, name: str, version: str, decision: str, reviewer: str) -> dict:
    try:
        v = client.get_model_version(name, version)
    except MlflowException as e:
        if e.error_code == "RESOURCE_DOES_NOT_EXIST":
            raise LookupError(f"{name} v{version}") from e
        raise
    if decision == "approved":
        for other in client.search_model_versions(max_results=10000):  # filtered in Python: names may contain quotes
            if other.name == name and str(other.version) != str(version) and other.tags.get("status") == "approved":
                client.set_model_version_tag(name, other.version, "status", "pending_review")
    for key, value in {"status": decision, "reviewed_by": reviewer,
                       "reviewed_at": datetime.now(UTC).isoformat()}.items():
        client.set_model_version_tag(name, version, key, value)
    return _version_row(client, client.get_model_version(name, v.version))
