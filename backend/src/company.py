"""Resolve a verified Casdoor owner without adding identity-provider fields to the ERD."""
from pydantic import PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict


class CompanySettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    COMPANY_BY_ORG: dict[str, PositiveInt] = {}


settings = CompanySettings()


def resolve_company(conn, owner: str) -> int | None:
    cid = settings.COMPANY_BY_ORG.get(owner)
    if cid and conn.execute("SELECT 1 FROM company WHERE company_id = %s", (cid,)).fetchone():
        return cid
    return None
