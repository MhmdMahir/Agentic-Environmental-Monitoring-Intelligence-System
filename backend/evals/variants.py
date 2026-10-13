"""Chatbot variants to compare. Add an entry, run it, compare the runs in the MLflow UI."""

from src.chatbot.model import TOOLS

BASELINE_MODEL = "gemini-3.7-flash"

VARIANTS = {
    # Exactly what the app runs today.
    "baseline": {"model": BASELINE_MODEL, "system_prompt": None, "tools": TOOLS},
    # Example prompt change.
    "concise": {
        "model": BASELINE_MODEL,
        "system_prompt": "You are the Armstrong environment-monitor assistant. Answer in at most three sentences. "
        "If a search returns nothing, say you found nothing. Never invent devices, sensors or numbers.",
        "tools": TOOLS,
    },
    # Gemini's hidden "thinking" was ~84% of output tokens. Do the scores hold with it off?
    "no_thinking": {"model": BASELINE_MODEL, "system_prompt": None, "tools": TOOLS, "thinking_budget": 0},
    # Cheaper, higher-quota model as the agent itself. Does it still pick the right tools?
    "lite": {"model": "gemini-3.5-flash-lite", "system_prompt": None, "tools": TOOLS},
    # Example tool change: does the bot cope without the schema tool?
    "no_schema_tool": {
        "model": BASELINE_MODEL,
        "system_prompt": None,
        "tools": [t for t in TOOLS if t.name != "get_database_schema"],
    },
}
