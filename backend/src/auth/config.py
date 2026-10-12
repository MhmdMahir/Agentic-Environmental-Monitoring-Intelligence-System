from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    CASDOOR_ENDPOINT: str
    CASDOOR_CLIENT_ID: str
    CASDOOR_CLIENT_SECRET: str
    CASDOOR_ORG: str
    CASDOOR_APP: str
    CASDOOR_CERT_PATH: str = "casdoor_cert.pem"
    REDIRECT_URI: str = "http://localhost:8080/auth/callback"


auth_settings = AuthConfig()
