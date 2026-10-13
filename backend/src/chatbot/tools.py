from dataclasses import dataclass

import psycopg
from langchain.tools import ToolRuntime, tool
from src.admin.casdoor import org_sdk
from src.chatbot.config import chatbot_settings


@dataclass
class ChatContext:
    """Set by the server from the verified login token, never by the model."""

    owner: str
    name: str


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


@tool
def get_my_profile(runtime: ToolRuntime[ChatContext]) -> dict:
    """Return the profile (name, display name, email, phone, roles) of the user currently chatting."""
    # No arguments on purpose: the model can't ask for anyone else's profile.
    ctx = runtime.context
    s = org_sdk(ctx.owner)
    u = s.get_user(ctx.name)
    # Whitelist: the Casdoor user object also holds password hash, tokens, MFA secrets.
    return {
        "name": u.name,
        "displayName": u.displayName,
        "email": u.email,
        "phone": u.phone,
        "roles": [r.name for r in s.get_user_roles(ctx.name)],
    }
