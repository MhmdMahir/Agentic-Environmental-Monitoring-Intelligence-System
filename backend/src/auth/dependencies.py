import jwt
from fastapi import HTTPException, Request

from src.auth.config import auth_settings
from src.auth.service import sessions

# Picks the signing key by the token's `kid`, so it works whichever Casdoor cert signed it.
jwks = jwt.PyJWKClient(f"{auth_settings.CASDOOR_ENDPOINT}/.well-known/jwks")


def current_user(request: Request) -> dict:
    token = sessions.get(request.cookies.get("session", ""))
    if not token:
        raise HTTPException(401, "Not logged in")
    try:
        key = jwks.get_signing_key_from_jwt(token).key
        # checks signature + expiry; audience checked below
        user = jwt.decode(token, key, algorithms=["RS256"], options={"verify_aud": False})
    except Exception:
        raise HTTPException(401, "Invalid or expired token")
    # Shared Casdoor app issues aud "<clientId>-org-<user's org>" for each org
    cid = auth_settings.CASDOOR_CLIENT_ID
    aud = user.get("aud")
    aud = aud if isinstance(aud, list) else [aud]
    if not {cid, f"{cid}-org-{user.get('owner')}"} & set(aud):
        raise HTTPException(401, "Invalid or expired token")
    return user
