from functools import lru_cache

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from src.chatbot.config import chatbot_settings


@lru_cache
def get_pool() -> ConnectionPool:
    """One shared pool per process, opened on first use so booting the app doesn't need Postgres."""
    pool = ConnectionPool(
        chatbot_settings.DATABASE_URL,
        kwargs={"row_factory": dict_row},
        min_size=1,
        max_size=10,
        open=False,
    )
    pool.open()
    return pool
