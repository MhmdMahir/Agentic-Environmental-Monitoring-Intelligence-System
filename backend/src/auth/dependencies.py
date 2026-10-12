from fastapi import HTTPException, Request

from src.auth.service import sdk


def current_user(request: Request) -> dict:
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(401, "Not logged in")
    try:
        return sdk.parse_jwt_token(token)  # checks signature + expiry
    except Exception:
        raise HTTPException(401, "Invalid or expired token")
