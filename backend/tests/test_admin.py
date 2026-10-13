from types import SimpleNamespace as NS
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from src.admin import casdoor
from src.admin.deps import FEATURES, ROLES, operator, org_admin, require_feature


def test_org_admin_rejects_non_admin():
    with pytest.raises(HTTPException) as e:
        org_admin({"owner": "acme", "isAdmin": False})
    assert e.value.status_code == 403


def test_org_admin_passes_admin():
    u = {"owner": "acme", "isAdmin": True}
    assert org_admin(u) is u


@pytest.mark.parametrize("roles", [[{"name": "feature_chatbot"}], ["feature_chatbot"]])
def test_require_feature_accepts_dict_or_str_roles(roles):
    u = {"roles": roles}
    assert require_feature("chatbot")(u) is u


def test_require_feature_403_without_role():
    with pytest.raises(HTTPException) as e:
        require_feature("chatbot")({"roles": [{"name": "feature_other"}]})
    assert e.value.status_code == 403


def test_require_feature_passes_admin_without_role():
    u = {"isAdmin": True, "roles": []}
    assert require_feature("chatbot")(u) is u


def role(name, users=()):
    return NS(name=name, users=list(users), owner="acme")


def test_set_features_adds_and_removes_only_the_diff():
    s = MagicMock()
    s.org_name = "acme"
    s.get_user_roles.return_value = [role("feature_other"), role("unrelated")]
    s.get_role.return_value = role("feature_chatbot")  # already exists
    casdoor.set_features(s, "bob", {"chatbot"})
    s.assign_role_to_user.assert_called_once_with("bob", "feature_chatbot")
    s.remove_role_from_user.assert_called_once_with("bob", "feature_other")


def test_set_features_empty_removes_all_feature_roles():
    s = MagicMock()
    s.get_user_roles.return_value = [role("feature_other"), role("feature_chatbot")]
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
    assert s.add_role.call_args.args[0].name == f"feature_{FEATURES[0]}"
    s.assign_role_to_user.assert_called_once()


def test_list_users_maps_roles_to_features():
    s = MagicMock()
    s.get_users.return_value = [NS(owner="acme", name="bob", email="b@x.com", isForbidden=True, isAdmin=True), NS(owner="acme", name="amy", email="a@x.com", isForbidden=False, isAdmin=False)]
    s.get_roles.return_value = [role("feature_chatbot", ["acme/bob"]), role("other", ["acme/amy"])]
    assert casdoor.list_users(s) == [
        {"name": "bob", "email": "b@x.com", "role": "viewer", "features": ["chatbot"], "suspended": True, "isAdmin": True},
        {"name": "amy", "email": "a@x.com", "role": "viewer", "features": [], "suspended": False, "isAdmin": False},
    ]


def test_list_users_reads_role():
    s = MagicMock()
    s.get_users.return_value = [NS(owner="acme", name="bob", email="b@x.com", isForbidden=False, isAdmin=False)]
    s.get_roles.return_value = [role("role_operator", ["acme/bob"])]
    assert casdoor.list_users(s)[0]["role"] == "operator"


def test_set_role_swaps_old_role_and_keeps_features():
    s = MagicMock()
    s.get_user_roles.return_value = [role("role_viewer"), role("feature_chatbot")]
    s.get_role.return_value = role("role_operator")
    casdoor.set_role(s, "bob", "operator")
    s.assign_role_to_user.assert_called_once_with("bob", "role_operator")
    s.remove_role_from_user.assert_called_once_with("bob", "role_viewer")


def test_set_role_same_role_no_writes():
    s = MagicMock()
    s.get_user_roles.return_value = [role("role_operator")]
    casdoor.set_role(s, "bob", "operator")
    s.assign_role_to_user.assert_not_called()
    s.remove_role_from_user.assert_not_called()


def test_set_role_creates_missing_role():
    s = MagicMock()
    s.org_name = "acme"
    s.get_user_roles.return_value = []
    s.get_role.return_value = None
    casdoor.set_role(s, "bob", "viewer")
    assert s.add_role.call_args.args[0].name == "role_viewer"


@pytest.mark.parametrize("u", [{"roles": [{"name": "role_operator"}]}, {"roles": ["role_operator"]}, {"isAdmin": True}])
def test_operator_passes_operator_or_admin(u):
    assert operator(u) is u


@pytest.mark.parametrize("u", [{"roles": [{"name": "role_viewer"}]}, {"roles": []}])
def test_operator_403_for_viewer(u):
    with pytest.raises(HTTPException) as e:
        operator(u)
    assert e.value.status_code == 403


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
    s.get_role.return_value = role("feature_chatbot")
    monkeypatch.setattr(admin_router, "org_sdk", lambda org: s)
    app.dependency_overrides[current_user] = lambda: ADMIN
    yield s
    app.dependency_overrides.clear()


def test_non_admin_gets_403(fake):
    app.dependency_overrides[current_user] = lambda: {"owner": "acme", "isAdmin": False}
    assert client.get("/admin/users").status_code == 403


def test_users_feature_can_view_list_but_not_edit(fake):
    fake.get_users.return_value = []
    fake.get_roles.return_value = []
    app.dependency_overrides[current_user] = lambda: {"owner": "acme", "name": "amy", "roles": ["feature_users"]}
    r = client.get("/admin/users")
    assert r.status_code == 200 and r.json()["canEdit"] is False
    assert client.put("/admin/users/bob/role", json={"role": "operator"}).status_code == 403
    assert client.put("/admin/users/bob/features", json={"features": ["chatbot"]}).status_code == 403
    assert client.post("/admin/users", json={"email": "b@x.com", "name": "bob"}).status_code == 403
    fake.assign_role_to_user.assert_not_called()


def test_admin_list_can_edit(fake):
    fake.get_users.return_value = []
    fake.get_roles.return_value = []
    assert client.get("/admin/users").json()["canEdit"] is True


def test_org_comes_from_token(fake, monkeypatch):
    seen = []
    monkeypatch.setattr(admin_router, "org_sdk", lambda org: seen.append(org) or fake)
    fake.get_users.return_value = []
    fake.get_roles.return_value = []
    r = client.get("/admin/users?org=evil")
    assert r.status_code == 200 and seen == ["acme"]
    assert r.json()["features"] == FEATURES
    assert r.json()["roles"] == ROLES


def test_put_role_ok(fake):
    r = client.put("/admin/users/bob/role", json={"role": "operator"})
    assert r.status_code == 200
    fake.assign_role_to_user.assert_called_once_with("bob", "role_operator")


def test_put_role_unknown_422_no_writes(fake):
    r = client.put("/admin/users/bob/role", json={"role": "admin"})
    assert r.status_code == 422
    fake.assign_role_to_user.assert_not_called()


def test_put_role_other_org_user_404_no_writes(fake):
    fake.get_user.return_value = None
    r = client.put("/admin/users/ghost/role", json={"role": "operator"})
    assert r.status_code == 404
    fake.assign_role_to_user.assert_not_called()


def test_put_features_ok(fake):
    r = client.put("/admin/users/bob/features", json={"features": ["chatbot"]})
    assert r.status_code == 200
    fake.assign_role_to_user.assert_called_once_with("bob", "feature_chatbot")


def test_put_features_unknown_feature_422_no_writes(fake):
    r = client.put("/admin/users/bob/features", json={"features": ["hacker"]})
    assert r.status_code == 422
    fake.assign_role_to_user.assert_not_called()


def test_put_features_other_org_user_404_no_writes(fake):
    fake.get_user.return_value = None
    r = client.put("/admin/users/ghost/features", json={"features": ["chatbot"]})
    assert r.status_code == 404
    fake.assign_role_to_user.assert_not_called()


def test_put_features_name_with_slash_rejected(fake):
    r = client.put("/admin/users/otherorg%2Fbob/features", json={"features": ["chatbot"]})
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
    r = client.post("/admin/users", json={"email": "b@x.com", "name": "bob", "features": ["chatbot"]})
    assert r.status_code == 201
    created = fake.add_user.call_args.args[0]
    assert created.owner == "acme" and created.email == "b@x.com" and created.password
    fake.assign_role_to_user.assert_any_call("bob", "feature_chatbot")
    fake.assign_role_to_user.assert_any_call("bob", "role_viewer")
    mail.assert_called_once()


def test_invite_with_operator_role(fake, mail):
    fake.get_user_by_email.return_value = None
    fake.get_user.return_value = None
    r = client.post("/admin/users", json={"email": "b@x.com", "name": "bob", "role": "operator"})
    assert r.status_code == 201 and r.json()["role"] == "operator"
    fake.assign_role_to_user.assert_called_once_with("bob", "role_operator")


def test_invite_unknown_role_422_nothing_created(fake, mail):
    r = client.post("/admin/users", json={"email": "b@x.com", "name": "bob", "role": "admin"})
    assert r.status_code == 422
    fake.add_user.assert_not_called()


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


def test_role_names_have_no_casdoor_forbidden_chars():
    # Casdoor rejects role names containing any of these.
    from src.admin.deps import PREFIX, ROLE_PREFIX

    for name in [PREFIX + f for f in FEATURES] + [ROLE_PREFIX + r for r in ROLES]:
        assert not set(name) & set('/?:#&%=+;'), name


def test_put_suspended_ok(fake):
    user = NS(owner="acme", name="bob", isForbidden=False, isAdmin=False)
    fake.get_user.return_value = user
    r = client.put("/admin/users/bob/suspended", json={"suspended": True, "isAdmin": True})
    assert r.status_code == 200
    assert user.isForbidden is True
    fake.update_user.assert_called_once_with(user)


def test_put_suspended_self_400_no_writes(fake):
    r = client.put("/admin/users/root/suspended", json={"suspended": True, "isAdmin": True})
    assert r.status_code == 400
    fake.update_user.assert_not_called()


def test_put_suspended_other_org_user_404_no_writes(fake):
    fake.get_user.return_value = None
    r = client.put("/admin/users/ghost/suspended", json={"suspended": True, "isAdmin": True})
    assert r.status_code == 404
    fake.update_user.assert_not_called()


def test_delete_suspended_user_ok(fake):
    user = NS(owner="acme", name="bob", isForbidden=True)
    fake.get_user.return_value = user
    assert client.delete("/admin/users/bob").status_code == 200
    fake.delete_user.assert_called_once_with(user)


def test_delete_active_user_409_no_writes(fake):
    fake.get_user.return_value = NS(owner="acme", name="bob", isForbidden=False)
    assert client.delete("/admin/users/bob").status_code == 409
    fake.delete_user.assert_not_called()


def test_delete_self_400_no_writes(fake):
    assert client.delete("/admin/users/root").status_code == 400
    fake.delete_user.assert_not_called()


def test_delete_other_org_user_404_no_writes(fake):
    fake.get_user.return_value = None
    assert client.delete("/admin/users/ghost").status_code == 404
    fake.delete_user.assert_not_called()
