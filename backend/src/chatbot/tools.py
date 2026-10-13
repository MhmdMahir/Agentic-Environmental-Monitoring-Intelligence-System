import psycopg
from langchain_core.tools import tool
from pydantic_settings import BaseSettings, SettingsConfigDict


class DbConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql://admin:123123@localhost:5432/armstrong"


db_settings = DbConfig()


@tool
def get_database_schema() -> str:
    """Return the tables and columns (name, type, nullability) of the application database."""
    with psycopg.connect(db_settings.DATABASE_URL) as conn:
        rows = conn.execute(
            "SELECT table_name, column_name, data_type, is_nullable "
            "FROM information_schema.columns WHERE table_schema = 'public' "
            "ORDER BY table_name, ordinal_position"
        ).fetchall()
    tables: dict[str, list[str]] = {}
    for table, col, typ, nullable in rows:
        tables.setdefault(table, []).append(
            f"  {col} {typ}{'' if nullable == 'YES' else ' NOT NULL'}"
        )
    return "\n".join(f"{t}\n" + "\n".join(cols) for t, cols in tables.items())
