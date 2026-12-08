import secrets
from functools import lru_cache

from casdoor.user import User
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from src.admin.deps import permissions
from src.auth.config import auth_settings
from src.auth.dependencies import current_user
from src.auth.service import sdk, sessions

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/login")
def login():
    # state = random value that blocks CSRF attacks on the callback
    state = secrets.token_urlsafe(16)
    url = sdk.get_auth_link(redirect_uri=auth_settings.REDIRECT_URI, state=state)
    resp = RedirectResponse(url)
    resp.set_cookie("oauth_state", state, httponly=True, max_age=300)
    return resp


@router.get("/callback")
def callback(code: str, state: str, request: Request):
    if state != request.cookies.get("oauth_state"):
        raise HTTPException(400, "Invalid state")
    token = sdk.get_oauth_token(code=code)
    if "access_token" not in token:  # SDK returns the error JSON instead of raising
        raise HTTPException(400, token.get("error_description", "Login failed"))
    sid = secrets.token_urlsafe(32)
    sessions[sid] = token["access_token"]
    resp = RedirectResponse("/dashboard")
    resp.set_cookie("session", sid, httponly=True)
    resp.delete_cookie("oauth_state")
    return resp


@lru_cache  # ponytail: never refreshes; restart backend after renaming an org in Casdoor
def org_display_name(org: str) -> str:
    return sdk.get_organization(org).displayName or org


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return {
        "name": user["name"],
        "email": user.get("email"),
        "org": org_display_name(user["owner"]),
        "isAdmin": bool(user.get("isAdmin")),
        "permissions": permissions(user),
    }


@router.get("/logout")
def logout(request: Request):
    sessions.pop(request.cookies.get("session", ""), None)
    resp = RedirectResponse("/")
    resp.delete_cookie("session")
    return resp


class PasswordIn(BaseModel):
    old_password: str
    new_password: str = Field(min_length=8)


@router.post("/password")
def change_password(body: PasswordIn, user: dict = Depends(current_user)):
    # Check the current password first:
    # the SDK call runs with the app's credentials, not the user's.
    check = User()
    check.owner, check.name, check.password = user["owner"], user["name"], body.old_password
    if not sdk.check_user_password(check):
        raise HTTPException(403, "Current password is wrong")
    if not sdk.set_password(user["owner"], user["name"], body.old_password, body.new_password):
        raise HTTPException(502, "Casdoor refused the password change")
    return {"ok": True}
