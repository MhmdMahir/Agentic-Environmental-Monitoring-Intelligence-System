import copy
from datetime import datetime, timezone

from casdoor.role import Role

from src.admin.deps import PREFIX
from src.auth.service import sdk


def org_sdk(org: str):
    # SDK methods read self.org_name; a shallow copy scoped to the caller's org keeps tenants apart.
    s = copy.copy(sdk)
    s.org_name = org
    return s


def ensure_role(s, feature: str) -> None:
    name = PREFIX + feature
    if s.get_role(name) is None:
        role = Role.new(s.org_name, name, datetime.now(timezone.utc).isoformat(), name, f"Access to {feature}")
        role.isEnabled = True
        s.add_role(role)


def set_features(s, username: str, wanted: set[str]) -> None:
    current = {r.name[len(PREFIX):] for r in s.get_user_roles(username) if r.name.startswith(PREFIX)}
    for f in wanted - current:
        ensure_role(s, f)
        s.assign_role_to_user(username, PREFIX + f)
    for f in current - wanted:
        s.remove_role_from_user(username, PREFIX + f)


def list_users(s) -> list[dict]:
    roles = [r for r in s.get_roles() if r.name.startswith(PREFIX)]
    return [
        {
            "name": u.name,
            "email": u.email,
            "features": sorted(r.name[len(PREFIX):] for r in roles if f"{u.owner}/{u.name}" in (r.users or [])),
        }
        for u in s.get_users()
    ]
