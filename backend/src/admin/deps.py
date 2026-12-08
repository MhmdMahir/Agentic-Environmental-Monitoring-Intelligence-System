from fastapi import Depends, HTTPException

from src.auth.dependencies import current_user

# One Casdoor role per feature, named "feature_<name>". Add a line to add a feature.
FEATURES = ["chatbot", "users"]  # "users" = Users & Access page (view only; edits stay admin-only)
PREFIX = "feature_"
# One Casdoor role per member role, named "role_<name>".
# A member with none counts as the first (viewer).
ROLES = ["viewer", "operator"]
ROLE_PREFIX = "role_"


def role_names(user: dict) -> set[str]:
    return {r["name"] if isinstance(r, dict) else r for r in user.get("roles") or []}


def org_admin(user: dict = Depends(current_user)) -> dict:
    if not user.get("isAdmin"):
        raise HTTPException(403, "Org admin only")
    return user


def is_operator(user: dict) -> bool:
    return bool(user.get("isAdmin")) or ROLE_PREFIX + "operator" in role_names(user)


def operator(user: dict = Depends(current_user)) -> dict:
    if not is_operator(user):
        raise HTTPException(403, "Operator only")
    return user


def can_chat(user: dict) -> bool:
    # Admins and operators always; anyone else when the admin ticks "chatbot" on the Users page.
    return is_operator(user) or PREFIX + "chatbot" in role_names(user)


def chatbot(user: dict = Depends(current_user)) -> dict:
    if not can_chat(user):
        raise HTTPException(403, "No chatbot access")
    return user


def can_view_users(user: dict) -> bool:
    return bool(user.get("isAdmin")) or PREFIX + "users" in role_names(user)


def users_viewer(user: dict = Depends(current_user)) -> dict:
    if not can_view_users(user):
        raise HTTPException(403, "No access to Users & Access")
    return user


def permissions(user: dict) -> list[str]:
    # Sent to the frontend by /auth/me to show/hide features;
    # the routes enforce them with the deps above.
    allowed = {
        "chatbot": can_chat(user),
        "users": can_view_users(user),
        "review_models": is_operator(user),
    }
    return [name for name, ok in allowed.items() if ok]


def require_feature(name: str):
    def dep(user: dict = Depends(current_user)) -> dict:
        if not user.get("isAdmin") and PREFIX + name not in role_names(user):
            raise HTTPException(403, f"Missing feature_ {name}")
        return user

    return dep
