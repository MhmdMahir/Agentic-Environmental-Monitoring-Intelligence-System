import os

import mlflow
import pytest

os.environ["MLFLOW_TRACKING_URI"] = ""  # keep test runs out of the chatbot experiment, whatever backend/.env says

for k, v in {
    "CASDOOR_ENDPOINT": "http://casdoor.test",
    "CASDOOR_CLIENT_ID": "cid",
    "CASDOOR_CLIENT_SECRET": "secret",
    "CASDOOR_ORG": "acme",
    "CASDOOR_APP": "app",
}.items():
    os.environ.setdefault(k, v)


@pytest.fixture
def mlflow_tmp(tmp_path, monkeypatch):
    uri = f"sqlite:///{tmp_path}/mlflow.db"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    mlflow.set_tracking_uri(uri)
    # sqlite store defaults artifacts to ./mlruns in the cwd; keep them in tmp_path instead
    mlflow.set_experiment(experiment_id=mlflow.create_experiment("vds-test", artifact_location=tmp_path.as_uri()))
    yield uri
