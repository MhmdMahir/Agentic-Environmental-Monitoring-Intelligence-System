from functools import cache

from langchain.agents import create_agent
from langchain.agents.middleware import wrap_model_call
from langchain_core.messages import SystemMessage
from langchain_openrouter import ChatOpenRouter
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from src.chatbot.config import chatbot_settings
from src.chatbot.tools import ChatContext, get_database_schema, get_my_profile, search_inventory
from src.company.context import company_context

TOOLS = [get_database_schema, get_my_profile, search_inventory]
MODEL = chatbot_settings.OPENROUTER_MODEL
MAX_TURNS = 3  # user turns the model sees; older ones stay saved in Postgres but aren't sent


@wrap_model_call
def last_turns(request, handler):
    """Send the model only the last MAX_TURNS turns.

    Cuts at user messages, so a tool call is never split from its result.
    """
    starts = [i for i, m in enumerate(request.messages) if m.type == "human"]
    if len(starts) > MAX_TURNS:
        request = request.override(messages=request.messages[starts[-MAX_TURNS] :])
    return handler(request)


@wrap_model_call
def company_prompt(request, handler):
    """The org's company description as the system message.

    Read fresh each call so admin edits apply at once.
    """
    ctx = company_context(request.runtime.context.owner)
    return handler(request.override(system_message=SystemMessage(ctx)) if ctx else request)


def make_model(
    name: str = MODEL, temperature: float = 1.0, thinking_budget: int | None = None
) -> ChatOpenRouter:
    """Chat model via OpenRouter ("provider/model" names).

    Shared by the app and the evals so both use the same settings.
    """
    if thinking_budget is None:
        reasoning = {"enabled": True}  # model picks how much to think
    elif thinking_budget == 0:
        reasoning = {"enabled": False}
    else:
        reasoning = {"max_tokens": thinking_budget}
    pinned = chatbot_settings.OPENROUTER_PROVIDER
    # The pin only applies to the app's model:
    # other models (eval variants, judge) aren't served by that provider.
    provider = (
        {"only": pinned.split(","), "allow_fallbacks": False} if pinned and name == MODEL else None
    )
    return ChatOpenRouter(
        model=name,
        temperature=temperature,
        # reasoning_details are passed back on later turns by ChatOpenRouter itself
        reasoning=reasoning,
        openrouter_provider=provider,
        max_tokens=None,
        timeout=60_000,  # milliseconds. None would let a stalled provider hang the chat forever
        max_retries=2,
        api_key=chatbot_settings.OPENROUTER_API_KEY,
    )


def build_agent(model, system_prompt: str | None, tools: list, checkpointer=None, middleware=()):
    """The agent with no storage choice: get_agent() adds Postgres history, evals pass none."""
    return create_agent(
        model,
        tools,
        system_prompt=system_prompt,
        context_schema=ChatContext,
        checkpointer=checkpointer,
        middleware=[last_turns, *middleware],
    )


@cache
def get_agent():
    """Agent whose per-thread chat history is persisted in Postgres."""
    # autocommit + dict_row are required by PostgresSaver
    pool = ConnectionPool(
        chatbot_settings.DATABASE_URL,
        kwargs={"autocommit": True, "row_factory": dict_row},
    )
    checkpointer = PostgresSaver(pool)
    checkpointer.setup()  # creates checkpoint tables on first run
    return build_agent(make_model(), None, TOOLS, checkpointer, [company_prompt])
