import mlflow
import pytest
from fastapi.testclient import TestClient
from mlflow import MlflowClient

from src.auth.dependencies import current_user
from src.main import app
from vds import tasks

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup(mlflow_tmp):
    login()
    yield
    app.dependency_overrides.clear()


def login(roles=("role_operator",)):
    app.dependency_overrides[current_user] = lambda: {"owner": "t-models", "name": "x", "roles": list(roles)}


def register(name, mae=1.0, baseline=2.0, prompt="q", with_run=True) -> str:
    c = MlflowClient()
    run_id = None
    if with_run:
        with mlflow.start_run() as r:
            mlflow.log_metrics({"mae": mae, "baseline_mae": baseline})
            mlflow.set_tag("vds.prompt", prompt)
        run_id = r.info.run_id
    if name not in {m.name for m in c.search_registered_models()}:
        c.create_registered_model(name)
    v = c.create_model_version(name, source=f"runs:/{run_id}/model" if run_id else "file:///tmp/m", run_id=run_id)
    c.set_model_version_tag(name, v.version, "status", "pending_review")
    c.set_model_version_tag(name, v.version, "verdict", "pass")
    return v.version


def review(name, version, decision):
    return client.post(f"/vds/models/{name}/versions/{version}/review", json={"decision": decision})


def test_list_shows_versions_with_metrics():
    register("m", mae=3.0)
    register("m", mae=1.0)
    rows = client.get("/vds/models").json()
    assert [(r["name"], r["version"]) for r in rows] == [("m", "2"), ("m", "1")]
    assert rows[0]["error_model"] == 1.0 and rows[0]["error_baseline"] == 2.0
    assert rows[0]["question"] == "q" and rows[0]["status"] == "pending_review" and rows[0]["verdict"] == "pass"


def test_list_survives_missing_run():
    register("m", with_run=False)
    [row] = client.get("/vds/models").json()
    assert row["error_model"] is None and row["question"] is None


def test_viewer_cannot_review_403():
    register("m")
    login(("role_viewer", "feature_chatbot"))
    assert client.get("/vds/models").status_code == 200
    assert review("m", "1", "approved").status_code == 403


def test_approve_resets_previous_approved():
    register("n")
    register("m")
    register("m")
    assert review("n", "1", "approved").status_code == 200
    assert review("m", "1", "approved").json()["status"] == "approved"
    r = review("m", "2", "approved").json()
    assert r["status"] == "approved" and r["reviewed_by"] == "x"
    status = {(x["name"], x["version"]): x["status"] for x in client.get("/vds/models").json()}
    assert status == {("m", "1"): "pending_review", ("m", "2"): "approved", ("n", "1"): "approved"}


def test_reject():
    register("m")
    r = review("m", "1", "rejected").json()
    assert r["status"] == "rejected" and r["reviewed_at"]


def test_unknown_version_404():
    register("m")
    assert review("m", "99", "approved").status_code == 404
    assert review("nope", "1", "approved").status_code == 404


def test_mlflow_down_502(monkeypatch):
    def down():
        raise ConnectionError("mlflow down")
    monkeypatch.setattr(tasks, "list_versions", down)
    assert client.get("/vds/models").status_code == 502


def test_quote_in_model_name_lists_and_reviews():
    register("o'brien")
    register("m")
    assert {r["name"] for r in client.get("/vds/models").json()} == {"o'brien", "m"}
    assert review("o'brien", "1", "approved").json()["status"] == "approved"


def test_concurrent_approvals_leave_one_approved(monkeypatch):
    import threading
    import time

    register("m")
    register("m")
    real = MlflowClient.search_model_versions

    def slow(self, *a, **kw):  # widen the read-then-write window so both requests read before either writes
        out = real(self, *a, **kw)
        time.sleep(0.3)
        return out
    monkeypatch.setattr(MlflowClient, "search_model_versions", slow)
    threads = [threading.Thread(target=tasks.review_version, args=("m", v, "approved", "x")) for v in ("1", "2")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    monkeypatch.setattr(MlflowClient, "search_model_versions", real)
    assert [r["status"] for r in client.get("/vds/models").json()].count("approved") == 1
