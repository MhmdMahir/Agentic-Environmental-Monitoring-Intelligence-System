from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from src.auth import router as auth_router
from src.auth.dependencies import current_user
from src.main import app

USER = {"owner": "abc-company", "name": "member", "isAdmin": False}
client = TestClient(app)


@pytest.fixture
def fake_sdk(monkeypatch):
    s = MagicMock()
    s.check_user_password.return_value = True
    s.set_password.return_value = True
    monkeypatch.setattr(auth_router, "sdk", s)
    app.dependency_overrides[current_user] = lambda: USER
    yield s
    app.dependency_overrides.clear()


def test_reset_password_changes_password_when_old_matches(fake_sdk):
    r = client.post("/auth/password", json={"old_password": "old-pass", "new_password": "new-pass-1"})
    assert r.status_code == 200
    fake_sdk.set_password.assert_called_once_with("abc-company", "member", "old-pass", "new-pass-1")


def test_reset_password_wrong_old_password_403_no_change(fake_sdk):
    fake_sdk.check_user_password.return_value = False
    r = client.post("/auth/password", json={"old_password": "wrong", "new_password": "new-pass-1"})
    assert r.status_code == 403
    fake_sdk.set_password.assert_not_called()


def test_reset_password_too_short_422_no_change(fake_sdk):
    r = client.post("/auth/password", json={"old_password": "old-pass", "new_password": "short"})
    assert r.status_code == 422
    fake_sdk.check_user_password.assert_not_called()
    fake_sdk.set_password.assert_not_called()
