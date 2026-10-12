from pathlib import Path

from casdoor import CasdoorSDK

from src.auth.config import auth_settings

sdk = CasdoorSDK(
    endpoint=auth_settings.CASDOOR_ENDPOINT,
    client_id=auth_settings.CASDOOR_CLIENT_ID,
    client_secret=auth_settings.CASDOOR_CLIENT_SECRET,
    certificate=Path(auth_settings.CASDOOR_CERT_PATH).read_text(),
    org_name=auth_settings.CASDOOR_ORG,
    application_name=auth_settings.CASDOOR_APP,
    # SDK otherwise rewrites :8000 to :7001 for the login page
    front_endpoint=auth_settings.CASDOOR_ENDPOINT,
)

# Casdoor JWTs exceed the 4096-byte cookie limit, so the cookie holds only a session id.
# ponytail: in-memory, lost on restart and not shared across workers; move to Redis/DB if needed.
sessions: dict[str, str] = {}
