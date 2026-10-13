from fastapi import Depends, HTTPException

from src.auth.dependencies import current_user

# One Casdoor role per feature, named "feature_<name>". Real names TBD; add a line to add a feature.
FEATURES = ["readings", "history", "alerts"]
PREFIX = "feature_"
# One Casdoor role per member role, named "role_<name>". A member with none counts as the first (viewer).
ROLES = ["viewer", "operator"]
ROLE_PREFIX = "role_"


def role_names(user: dict) -> set[str]:
    return {r["name"] if isinstance(r, dict) else r for r in user.get("roles") or []}


def org_admin(user: dict = Depends(current_user)) -> dict:
    if not user.get("isAdmin"):
        raise HTTPException(403, "Org admin only")
    return user


def operator(user: dict = Depends(current_user)) -> dict:
    if not user.get("isAdmin") and ROLE_PREFIX + "operator" not in role_names(user):
        raise HTTPException(403, "Operator only")
    return user


def require_feature(name: str):
    def dep(user: dict = Depends(current_user)) -> dict:
        if not user.get("isAdmin") and PREFIX + name not in role_names(user):
            raise HTTPException(403, f"Missing feature_ {name}")
        return user

    return dep
