from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from src.admin.casdoor import list_users, org_sdk, set_features
from src.admin.deps import FEATURES, org_admin

router = APIRouter(prefix="/admin", tags=["admin"])


class FeaturesIn(BaseModel):
    features: list[str]


def check_features(features: list[str]) -> None:
    bad = set(features) - set(FEATURES)
    if bad:
        raise HTTPException(422, f"Unknown features: {sorted(bad)}")


def check_name(name: str) -> None:
    # SDK get_id() treats "org/name" as a full id, which would reach another org.
    if "/" in name:
        raise HTTPException(422, "Invalid username")


@router.get("/users")
def users(admin: dict = Depends(org_admin)):
    return {"features": FEATURES, "users": list_users(org_sdk(admin["owner"]))}


@router.put("/users/{name}/features")
def put_features(name: str, body: FeaturesIn, admin: dict = Depends(org_admin)):
    check_name(name)
    check_features(body.features)
    s = org_sdk(admin["owner"])
    if s.get_user(name) is None:
        raise HTTPException(404, "No such user")
    set_features(s, name, set(body.features))
    return {"features": sorted(body.features)}
