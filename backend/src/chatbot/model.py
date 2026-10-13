from functools import cache

from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from src.chatbot.config import chatbot_settings
from src.chatbot.tools import ChatContext, get_database_schema, get_my_profile, search_inventory


@cache
def get_agent():
    """Agent whose per-thread chat history is persisted in Postgres."""
    model = ChatGoogleGenerativeAI(
        model="gemini-3.7-flash",
        temperature=1.0,  # Gemini 3.0+ defaults to 1.0
        max_tokens=None,
        timeout=None,
        max_retries=2,
        api_key=chatbot_settings.GOOGLE_API_KEY,
    )
    # autocommit + dict_row are required by PostgresSaver
    pool = ConnectionPool(
        chatbot_settings.DATABASE_URL,
        kwargs={"autocommit": True, "row_factory": dict_row},
    )
    checkpointer = PostgresSaver(pool)
    checkpointer.setup()  # creates checkpoint tables on first run
    return create_agent(
        model,
        [get_database_schema, get_my_profile, search_inventory],
        context_schema=ChatContext,
        checkpointer=checkpointer,
    )
