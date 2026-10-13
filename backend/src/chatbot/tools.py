import psycopg
from langchain_core.tools import tool
from src.chatbot.config import chatbot_settings


@tool
def get_database_schema() -> str:
    """Return the tables and columns (name, type, nullability) of the application database."""
    with psycopg.connect(chatbot_settings.DATABASE_URL) as conn:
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
