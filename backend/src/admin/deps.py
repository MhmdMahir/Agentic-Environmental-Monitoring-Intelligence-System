from fastapi import Depends, HTTPException

from src.auth.dependencies import current_user

# One Casdoor role per feature, named "feature:<name>". Real names TBD; add a line to add a feature.
FEATURES = ["readings", "history", "alerts"]
PREFIX = "feature:"


def org_admin(user: dict = Depends(current_user)) -> dict:
    if not user.get("isAdmin"):
        raise HTTPException(403, "Org admin only")
    return user


def require_feature(name: str):
    def dep(user: dict = Depends(current_user)) -> dict:
        roles = {r["name"] if isinstance(r, dict) else r for r in user.get("roles") or []}
        if PREFIX + name not in roles:
            raise HTTPException(403, f"Missing feature: {name}")
        return user

    return dep
