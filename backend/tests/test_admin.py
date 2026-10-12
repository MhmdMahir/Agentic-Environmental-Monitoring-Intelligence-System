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
