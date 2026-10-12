import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from src.auth.config import auth_settings
from src.auth.dependencies import current_user
from src.auth.service import sdk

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
    resp = RedirectResponse("/dashboard")
    resp.set_cookie("access_token", token["access_token"], httponly=True)
    resp.delete_cookie("oauth_state")
    return resp


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return {"name": user["name"], "email": user.get("email")}


@router.get("/logout")
def logout():
    resp = RedirectResponse("/")
    resp.delete_cookie("access_token")
    return resp
