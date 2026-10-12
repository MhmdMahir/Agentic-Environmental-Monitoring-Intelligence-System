from pydantic_settings import BaseSettings, SettingsConfigDict

from src.auth.config import auth_settings


class AdminConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASS: str = ""
    SMTP_FROM: str = ""
    # Where the invitee sets a password. Verify this path against your Casdoor (Task 6, step 3).
    INVITE_LINK: str = f"{auth_settings.CASDOOR_ENDPOINT}/forget/{auth_settings.CASDOOR_APP}"


admin_settings = AdminConfig()
