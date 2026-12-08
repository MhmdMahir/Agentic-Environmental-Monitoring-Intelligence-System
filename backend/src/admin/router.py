import secrets
import string
from datetime import datetime, timezone

from casdoor.user import User
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr

from src.admin.casdoor import list_users, org_sdk, set_features, set_role, set_suspended
from src.admin.deps import FEATURES, ROLES, org_admin, users_viewer
from src.admin.mail import send_invite
from src.auth.router import org_display_name

router = APIRouter(prefix="/admin", tags=["admin"])

PASSWORD_CHARS = string.ascii_letters + string.digits


def new_password() -> str:
    return "".join(secrets.choice(PASSWORD_CHARS) for _ in range(10))


class FeaturesIn(BaseModel):
    features: list[str]


class RoleIn(BaseModel):
    role: str


class SuspendedIn(BaseModel):
    suspended: bool


class InviteIn(BaseModel):
    email: EmailStr
    name: str
    role: str = ROLES[0]
    features: list[str] = []


def check_features(features: list[str]) -> None:
    bad = set(features) - set(FEATURES)
    if bad:
        raise HTTPException(422, f"Unknown features: {sorted(bad)}")


def check_role(role: str) -> None:
    if role not in ROLES:
        raise HTTPException(422, f"Unknown role: {role}")


def check_name(name: str) -> None:
    # SDK get_id() treats "org/name" as a full id, which would reach another org.
    if "/" in name:
        raise HTTPException(422, "Invalid username")


@router.get("/users")
def users(viewer: dict = Depends(users_viewer)):
    # Viewers with the "users" feature get the list read-only; every write below stays org_admin.
    return {
        "features": FEATURES,
        "roles": ROLES,
        "users": list_users(org_sdk(viewer["owner"])),
        "canEdit": bool(viewer.get("isAdmin")),
    }


@router.put("/users/{name}/features")
def put_features(name: str, body: FeaturesIn, admin: dict = Depends(org_admin)):
    check_name(name)
    check_features(body.features)
    s = org_sdk(admin["owner"])
    if s.get_user(name) is None:
        raise HTTPException(404, "No such user")
    set_features(s, name, set(body.features))
    return {"features": sorted(body.features)}


@router.put("/users/{name}/role")
def put_role(name: str, body: RoleIn, admin: dict = Depends(org_admin)):
    check_name(name)
    check_role(body.role)
    s = org_sdk(admin["owner"])
    if s.get_user(name) is None:
        raise HTTPException(404, "No such user")
    set_role(s, name, body.role)
    return {"role": body.role}


@router.put("/users/{name}/suspended")
def put_suspended(name: str, body: SuspendedIn, admin: dict = Depends(org_admin)):
    check_name(name)
    if name == admin["name"]:
        raise HTTPException(400, "You can't suspend yourself")
    s = org_sdk(admin["owner"])
    user = s.get_user(name)
    if user is None:
        raise HTTPException(404, "No such user")
    set_suspended(s, user, body.suspended)
    return {"suspended": body.suspended}


@router.delete("/users/{name}")
def delete_user(name: str, admin: dict = Depends(org_admin)):
    check_name(name)
    if name == admin["name"]:
        raise HTTPException(400, "You can't delete yourself")
    s = org_sdk(admin["owner"])
    user = s.get_user(name)
    if user is None:
        raise HTTPException(404, "No such user")
    if not user.isForbidden:
        raise HTTPException(409, "Suspend the user before deleting")
    s.delete_user(user)
    return {"deleted": name}


@router.post("/users", status_code=201)
def invite(body: InviteIn, admin: dict = Depends(org_admin)):
    check_name(body.name)
    check_role(body.role)
    check_features(body.features)
    org = admin["owner"]
    s = org_sdk(org)
    if s.get_user_by_email(body.email) is not None or s.get_user(body.name) is not None:
        raise HTTPException(409, "User already exists")
    password = new_password()
    user = User.new(org, body.name, datetime.now(timezone.utc).isoformat(), body.name, body.email)
    user.password = password
    s.add_user(user)
    set_role(s, body.name, body.role)
    set_features(s, body.name, set(body.features))
    try:
        send_invite(body.email, body.name, org_display_name(org), password)
    except Exception:
        raise HTTPException(502, "user created, email failed")
    return {
        "name": body.name,
        "email": body.email,
        "role": body.role,
        "features": sorted(body.features),
    }
