from functools import cache

from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from src.chatbot.config import chatbot_settings
from src.chatbot.tools import ChatContext, get_database_schema, get_my_profile, search_inventory

TOOLS = [get_database_schema, get_my_profile, search_inventory]


def make_model(
    name: str = "gemini-3.7-flash", temperature: float = 1.0, thinking_budget: int | None = None
) -> ChatGoogleGenerativeAI:
    """Gemini chat model. Shared by the app and the evals so both use the same settings."""
    return ChatGoogleGenerativeAI(
        model=name,
        temperature=temperature,  # Gemini 3.0+ defaults to 1.0
        thinking_budget=thinking_budget,  # None = Gemini's default thinking; 0 = off
        max_tokens=None,
        timeout=None,
        max_retries=2,
        api_key=chatbot_settings.GOOGLE_API_KEY,
    )


def build_agent(model, system_prompt: str | None, tools: list, checkpointer=None):
    """The agent with no storage choice: get_agent() adds Postgres history, evals pass none."""
    return create_agent(
        model, tools, system_prompt=system_prompt, context_schema=ChatContext, checkpointer=checkpointer
    )


@cache
def get_agent():
    """Keep LangGraph bookkeeping outside the monitoring database."""
    if chatbot_settings.CHAT_DATABASE_URL:
        pool = ConnectionPool(
            chatbot_settings.CHAT_DATABASE_URL,
            kwargs={"autocommit": True, "row_factory": dict_row},
        )
        checkpointer = PostgresSaver(pool)
        checkpointer.setup()
    else:
        checkpointer = InMemorySaver()
    return build_agent(make_model(), None, TOOLS, checkpointer)
