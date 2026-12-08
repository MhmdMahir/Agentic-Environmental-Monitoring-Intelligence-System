import copy
from datetime import datetime, timezone

from casdoor.role import Role

from src.admin.deps import PREFIX, ROLE_PREFIX, ROLES
from src.auth.service import sdk


def org_sdk(org: str):
    # SDK methods read self.org_name; a shallow copy scoped to the caller's org keeps tenants apart.
    s = copy.copy(sdk)
    s.org_name = org
    return s


def ensure_role(s, name: str, description: str) -> None:
    if s.get_role(name) is None:
        role = Role.new(s.org_name, name, datetime.now(timezone.utc).isoformat(), name, description)
        role.isEnabled = True
        s.add_role(role)


def set_features(s, username: str, wanted: set[str]) -> None:
    current = {
        r.name[len(PREFIX) :] for r in s.get_user_roles(username) if r.name.startswith(PREFIX)
    }
    for f in wanted - current:
        ensure_role(s, PREFIX + f, f"Access to {f}")
        s.assign_role_to_user(username, PREFIX + f)
    for f in current - wanted:
        s.remove_role_from_user(username, PREFIX + f)


def set_role(s, username: str, wanted: str) -> None:
    target = ROLE_PREFIX + wanted
    current = {r.name for r in s.get_user_roles(username) if r.name.startswith(ROLE_PREFIX)}
    if target not in current:
        ensure_role(s, target, f"{wanted} member role")
        s.assign_role_to_user(username, target)
    for name in current - {target}:
        s.remove_role_from_user(username, name)


def set_suspended(s, user, suspended: bool) -> None:
    # Casdoor refuses new logins for isForbidden users;
    # an already-issued token lives until it expires.
    user.isForbidden = suspended
    s.update_user(user)


def list_users(s) -> list[dict]:
    all_roles = s.get_roles()
    features = [r for r in all_roles if r.name.startswith(PREFIX)]
    roles = [r for r in all_roles if r.name.startswith(ROLE_PREFIX)]

    def mine(rs, u):
        return [r for r in rs if f"{u.owner}/{u.name}" in (r.users or [])]

    return [
        {
            "name": u.name,
            "email": u.email,
            "role": next((r.name[len(ROLE_PREFIX) :] for r in mine(roles, u)), ROLES[0]),
            "features": sorted(r.name[len(PREFIX) :] for r in mine(features, u)),
            "suspended": bool(u.isForbidden),
            "isAdmin": bool(u.isAdmin),
        }
        for u in s.get_users()
    ]
