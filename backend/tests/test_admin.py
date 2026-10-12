from types import SimpleNamespace as NS
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from src.admin import casdoor
from src.admin.deps import FEATURES, org_admin, require_feature


def test_org_admin_rejects_non_admin():
    with pytest.raises(HTTPException) as e:
        org_admin({"owner": "acme", "isAdmin": False})
    assert e.value.status_code == 403


def test_org_admin_passes_admin():
    u = {"owner": "acme", "isAdmin": True}
    assert org_admin(u) is u


@pytest.mark.parametrize("roles", [[{"name": "feature:alerts"}], ["feature:alerts"]])
def test_require_feature_accepts_dict_or_str_roles(roles):
    u = {"roles": roles}
    assert require_feature("alerts")(u) is u


def test_require_feature_403_without_role():
    with pytest.raises(HTTPException) as e:
        require_feature("alerts")({"roles": [{"name": "feature:history"}]})
    assert e.value.status_code == 403


def role(name, users=()):
    return NS(name=name, users=list(users), owner="acme")


def test_set_features_adds_and_removes_only_the_diff():
    s = MagicMock()
    s.org_name = "acme"
    s.get_user_roles.return_value = [role("feature:history"), role("unrelated")]
    s.get_role.return_value = role("feature:alerts")  # already exists
    casdoor.set_features(s, "bob", {"alerts"})
    s.assign_role_to_user.assert_called_once_with("bob", "feature:alerts")
    s.remove_role_from_user.assert_called_once_with("bob", "feature:history")


def test_set_features_empty_removes_all_feature_roles():
    s = MagicMock()
    s.get_user_roles.return_value = [role("feature:history"), role("feature:alerts")]
    casdoor.set_features(s, "bob", set())
    assert s.remove_role_from_user.call_count == 2
    s.assign_role_to_user.assert_not_called()


def test_set_features_creates_missing_role():
    s = MagicMock()
    s.org_name = "acme"
    s.get_user_roles.return_value = []
    s.get_role.return_value = None
    casdoor.set_features(s, "bob", {FEATURES[0]})
    s.add_role.assert_called_once()
    assert s.add_role.call_args.args[0].name == f"feature:{FEATURES[0]}"
    s.assign_role_to_user.assert_called_once()


def test_list_users_maps_roles_to_features():
    s = MagicMock()
    s.get_users.return_value = [NS(owner="acme", name="bob", email="b@x.com"), NS(owner="acme", name="amy", email="a@x.com")]
    s.get_roles.return_value = [role("feature:alerts", ["acme/bob"]), role("other", ["acme/amy"])]
    assert casdoor.list_users(s) == [
        {"name": "bob", "email": "b@x.com", "features": ["alerts"]},
        {"name": "amy", "email": "a@x.com", "features": []},
    ]


from fastapi.testclient import TestClient

from src.admin import router as admin_router
from src.auth.dependencies import current_user
from src.main import app

ADMIN = {"owner": "acme", "isAdmin": True, "name": "root"}
client = TestClient(app)


@pytest.fixture
def fake(monkeypatch):
    s = MagicMock()
    s.org_name = "acme"
    s.get_user.return_value = NS(owner="acme", name="bob")
    s.get_user_roles.return_value = []
    s.get_role.return_value = role("feature:alerts")
    monkeypatch.setattr(admin_router, "org_sdk", lambda org: s)
    app.dependency_overrides[current_user] = lambda: ADMIN
    yield s
    app.dependency_overrides.clear()


def test_non_admin_gets_403(fake):
    app.dependency_overrides[current_user] = lambda: {"owner": "acme", "isAdmin": False}
    assert client.get("/admin/users").status_code == 403


def test_org_comes_from_token(fake, monkeypatch):
    seen = []
    monkeypatch.setattr(admin_router, "org_sdk", lambda org: seen.append(org) or fake)
    fake.get_users.return_value = []
    fake.get_roles.return_value = []
    r = client.get("/admin/users?org=evil")
    assert r.status_code == 200 and seen == ["acme"]
    assert r.json()["features"] == FEATURES


def test_put_features_ok(fake):
    r = client.put("/admin/users/bob/features", json={"features": ["alerts"]})
    assert r.status_code == 200
    fake.assign_role_to_user.assert_called_once_with("bob", "feature:alerts")


def test_put_features_unknown_feature_422_no_writes(fake):
    r = client.put("/admin/users/bob/features", json={"features": ["hacker"]})
    assert r.status_code == 422
    fake.assign_role_to_user.assert_not_called()


def test_put_features_other_org_user_404_no_writes(fake):
    fake.get_user.return_value = None
    r = client.put("/admin/users/ghost/features", json={"features": ["alerts"]})
    assert r.status_code == 404
    fake.assign_role_to_user.assert_not_called()


def test_put_features_name_with_slash_rejected(fake):
    r = client.put("/admin/users/otherorg%2Fbob/features", json={"features": ["alerts"]})
    assert r.status_code in (404, 422)
    fake.assign_role_to_user.assert_not_called()


def test_check_name_rejects_slash():
    # The path form above cannot reach check_name (a path segment never holds "/"), so pin it directly.
    with pytest.raises(HTTPException) as e:
        admin_router.check_name("otherorg/bob")
    assert e.value.status_code == 422


@pytest.fixture
def mail(monkeypatch):
    sent = MagicMock()
    monkeypatch.setattr(admin_router, "send_invite", sent)
    monkeypatch.setattr(admin_router, "org_display_name", lambda org: "Acme Inc")
    return sent


def test_invite_ok(fake, mail):
    fake.get_user_by_email.return_value = None
    fake.get_user.return_value = None
    r = client.post("/admin/users", json={"email": "b@x.com", "name": "bob", "features": ["alerts"]})
    assert r.status_code == 201
    created = fake.add_user.call_args.args[0]
    assert created.owner == "acme" and created.email == "b@x.com" and created.password
    fake.assign_role_to_user.assert_called_once_with("bob", "feature:alerts")
    mail.assert_called_once()


def test_invite_duplicate_email_409_no_mail(fake, mail):
    fake.get_user_by_email.return_value = NS(name="bob")
    r = client.post("/admin/users", json={"email": "b@x.com", "name": "bob2", "features": []})
    assert r.status_code == 409
    fake.add_user.assert_not_called()
    mail.assert_not_called()


def test_invite_unknown_feature_422_nothing_created(fake, mail):
    r = client.post("/admin/users", json={"email": "b@x.com", "name": "bob", "features": ["hacker"]})
    assert r.status_code == 422
    fake.add_user.assert_not_called()


def test_invite_email_failure_502_user_kept(fake, mail):
    fake.get_user_by_email.return_value = None
    fake.get_user.return_value = None
    mail.side_effect = OSError("smtp down")
    r = client.post("/admin/users", json={"email": "b@x.com", "name": "bob", "features": []})
    assert r.status_code == 502
    assert "user created, email failed" in r.json()["detail"]
    fake.add_user.assert_called_once()


def test_invite_bad_email_422(fake, mail):
    r = client.post("/admin/users", json={"email": "nope", "name": "bob", "features": []})
    assert r.status_code == 422


def test_invite_slash_name_422_nothing_created(fake, mail):
    r = client.post("/admin/users", json={"email": "b@x.com", "name": "otherorg/bob", "features": []})
    assert r.status_code == 422
    fake.add_user.assert_not_called()
    mail.assert_not_called()


def test_invite_emails_the_generated_password(fake, mail):
    fake.get_user_by_email.return_value = None
    fake.get_user.return_value = None
    r = client.post("/admin/users", json={"email": "b@x.com", "name": "bob", "features": []})
    assert r.status_code == 201
    created = fake.add_user.call_args.args[0]
    assert mail.call_args.args[3] == created.password


def test_invite_password_is_10_characters(fake, mail):
    fake.get_user_by_email.return_value = None
    fake.get_user.return_value = None
    r = client.post("/admin/users", json={"email": "b@x.com", "name": "bob", "features": []})
    assert r.status_code == 201
    assert len(mail.call_args.args[3]) == 10


def test_invite_body_has_company_username_password_lines():
    from src.admin.mail import invite_body

    assert invite_body("abc-company", "member", "Ab3dEf9gHi") == (
        "Company: abc-company\nUsername: member\nPassword: Ab3dEf9gHi\n"
    )
