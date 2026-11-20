"""Persistent VDS hypothesis chats: one vds_chat row per conversation, per user.

Each message loads the row, rebuilds vds.hypothesis.Session from its saved state (no AI call to re-read the
data), runs respond(), and saves the row. The agent itself is documented in vds/HYPOTHESIS_AGENT.md.
"""
import logging
import uuid
from functools import cache
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.admin.deps import chatbot
from src.db import get_pool

log = logging.getLogger(__name__)
BACKEND = Path(__file__).resolve().parents[2]


class VdsSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    VDS_DATA_PATH: Path = BACKEND / "vds/data-profiling-test/data.csv"  # ponytail: one fixed dataset for every chat
    VDS_OUT_DIR: Path = BACKEND.parent / "data/vds/hypotheses"  # approved configs + their CSVs, per chat id


settings = VdsSettings()
router = APIRouter(prefix="/vds", tags=["vds"])


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@cache
def _ask():
    from vds.hypothesis import make_ask  # lazy: needs the VDS deps and OPENROUTER_API_KEY, not needed to boot

    return make_ask()


def get_ask():
    return _ask()


def _uuid(chat_id: str) -> uuid.UUID:
    try:
        return uuid.UUID(chat_id)
    except ValueError:
        raise HTTPException(404, "Chat not found")


def _who(user: dict) -> dict:
    return {"owner": user["owner"], "username": user["name"]}


@router.get("/chats")
def list_chats(user: dict = Depends(chatbot)):
    with get_pool().connection() as conn:
        return conn.execute(
            "SELECT id, title, state, updated_at FROM vds_chat WHERE owner = %(owner)s AND username = %(username)s "
            "ORDER BY updated_at DESC", _who(user)).fetchall()


@router.post("/chats")
def create_chat(user: dict = Depends(chatbot)):
    with get_pool().connection() as conn:
        return conn.execute("INSERT INTO vds_chat (owner, username) VALUES (%(owner)s, %(username)s) RETURNING id",
                            _who(user)).fetchone()


@router.get("/chats/{chat_id}")
def get_chat(chat_id: str, user: dict = Depends(chatbot)):
    with get_pool().connection() as conn:
        row = conn.execute(
            "SELECT id, title, state, messages FROM vds_chat "
            "WHERE id = %(id)s AND owner = %(owner)s AND username = %(username)s",
            {"id": _uuid(chat_id), **_who(user)}).fetchone()
    if not row:
        raise HTTPException(404, "Chat not found")
    return row


@router.delete("/chats/{chat_id}", status_code=204)
def delete_chat(chat_id: str, user: dict = Depends(chatbot)):
    with get_pool().connection() as conn:
        gone = conn.execute("DELETE FROM vds_chat WHERE id = %(id)s AND owner = %(owner)s AND username = %(username)s",
                            {"id": _uuid(chat_id), **_who(user)}).rowcount
    if not gone:
        raise HTTPException(404, "Chat not found")
    return Response(status_code=204)


@router.post("/chats/{chat_id}/messages")
def send_message(chat_id: str, body: MessageIn, user: dict = Depends(chatbot), ask=Depends(get_ask)):
    from vds.hypothesis import Session

    if not settings.VDS_DATA_PATH.exists():
        raise HTTPException(503, f"VDS data file not found at {settings.VDS_DATA_PATH}. Set VDS_DATA_PATH.")
    # No DB connection is held during the AI call (it can take minutes, and the pool is shared with the
    # rest of the app). Instead the save only succeeds if nobody else saved this chat in the meantime.
    with get_pool().connection() as conn:
        row = conn.execute(
            "SELECT id, session, messages, updated_at FROM vds_chat "
            "WHERE id = %(id)s AND owner = %(owner)s AND username = %(username)s",
            {"id": _uuid(chat_id), **_who(user)}).fetchone()
    if not row:
        raise HTTPException(404, "Chat not found")
    if row["session"] and row["session"]["state"] == "done":
        raise HTTPException(409, "This chat is finished. Start a new chat.")
    out_dir = settings.VDS_OUT_DIR / str(row["id"])
    try:
        s = (Session.from_state(settings.VDS_DATA_PATH, out_dir, ask, row["session"]) if row["session"]
             else Session(settings.VDS_DATA_PATH, out_dir, ask))
        reply = s.respond(body.text)
    except Exception:
        log.exception("VDS agent failed on chat %s", row["id"])
        raise HTTPException(502, "The VDS agent failed. Please try again.")
    messages = row["messages"] + [{"role": "user", "content": body.text}, {"role": "assistant", "content": reply}]
    with get_pool().connection() as conn:
        saved = conn.execute(
            "UPDATE vds_chat SET session = %(session)s, messages = %(messages)s, state = %(state)s, "
            "title = CASE WHEN title = '' THEN %(title)s ELSE title END, updated_at = now() "
            "WHERE id = %(id)s AND updated_at = %(seen)s",
            {"session": Jsonb(s.to_state()), "messages": Jsonb(messages), "state": s.state,
             "title": body.text[:80], "id": row["id"], "seen": row["updated_at"]}).rowcount
    if not saved:
        raise HTTPException(409, "This chat changed in another tab. Reload it and try again.")
    return {"reply": reply, "state": s.state}
