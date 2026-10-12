import secrets
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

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
    return {"name": user["name"], "email": user.get("email"), "org": org_display_name(user["owner"])}


@router.get("/logout")
def logout(request: Request):
    sessions.pop(request.cookies.get("session", ""), None)
    resp = RedirectResponse("/")
    resp.delete_cookie("session")
    return resp
