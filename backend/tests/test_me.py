import pytest
from fastapi.testclient import TestClient

from src.auth import router as auth_router
from src.auth.dependencies import current_user
from src.main import app

client = TestClient(app)


@pytest.fixture
def as_user(monkeypatch):
    monkeypatch.setattr(auth_router, "org_display_name", lambda org: "Org")
    yield lambda user: app.dependency_overrides.__setitem__(current_user, lambda: user)
    app.dependency_overrides.clear()


def test_me_reports_admin(as_user):
    as_user({"owner": "abc-company", "name": "boss", "isAdmin": True})
    assert client.get("/auth/me").json()["isAdmin"] is True


def test_me_reports_non_admin(as_user):
    as_user({"owner": "abc-company", "name": "member", "isAdmin": False})
    assert client.get("/auth/me").json()["isAdmin"] is False


def test_me_permissions(as_user):
    for user, expected in [
        ({"isAdmin": True}, ["chatbot", "users", "review_models"]),
        ({"isAdmin": False, "roles": ["feature_users"]}, ["users"]),
        ({"isAdmin": False, "roles": ["role_operator"]}, ["chatbot", "review_models"]),
        ({"isAdmin": False, "roles": ["role_viewer", "feature_chatbot"]}, ["chatbot"]),
        ({"isAdmin": False, "roles": ["role_viewer"]}, []),
        ({"isAdmin": False}, []),
    ]:
        as_user({"owner": "abc-company", "name": "x", **user})
        assert client.get("/auth/me").json()["permissions"] == expected
