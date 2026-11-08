from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from src.chatbot.model import MAX_TURNS, TOOLS, build_agent
from src.chatbot.tools import ChatContext

SEEN: list = []


class RecordingModel(GenericFakeChatModel):
    """Fake model that remembers the messages it was sent, so we can see the system prompt."""

    def _generate(self, messages, *args, **kwargs):
        SEEN.append(messages)
        return super()._generate(messages, *args, **kwargs)


def _run(system_prompt):
    SEEN.clear()
    agent = build_agent(RecordingModel(messages=iter([AIMessage("hello")])), system_prompt, [])
    result = agent.invoke({"messages": [("user", "hi")]}, context=ChatContext(owner="o", name="u"))
    return result["messages"][-1].text, SEEN[0]


def test_system_prompt_reaches_model():
    reply, sent = _run("Answer in one word.")
    assert reply == "hello"
    assert sent[0].type == "system" and "Answer in one word." in sent[0].text


def test_no_system_prompt_sends_only_the_user_message():
    _, sent = _run(None)
    assert [m.type for m in sent] == ["human"]


def test_tools_constant_lists_the_three_chat_tools():
    assert [t.name for t in TOOLS] == ["get_database_schema", "get_my_profile", "search_inventory"]


def test_make_model_maps_thinking_budget_to_reasoning(monkeypatch):
    from src.chatbot import model as model_module

    monkeypatch.setattr(model_module, "ChatOpenRouter", lambda **kw: kw)
    assert model_module.make_model()["reasoning"] == {"enabled": True}
    assert model_module.make_model(thinking_budget=0)["reasoning"] == {"enabled": False}
    assert model_module.make_model(thinking_budget=512)["reasoning"] == {"max_tokens": 512}
    assert model_module.make_model()["timeout"] == 60_000  # ChatOpenRouter takes milliseconds


def test_provider_pin_only_applies_to_the_app_model(monkeypatch):
    from src.chatbot import model as model_module

    monkeypatch.setattr(model_module, "ChatOpenRouter", lambda **kw: kw)
    monkeypatch.setattr(model_module.chatbot_settings, "OPENROUTER_PROVIDER", "a/fp4,b")
    assert model_module.make_model()["openrouter_provider"] == {"only": ["a/fp4", "b"], "allow_fallbacks": False}
    assert model_module.make_model("google/gemini-3.5-flash-lite")["openrouter_provider"] is None
    monkeypatch.setattr(model_module.chatbot_settings, "OPENROUTER_PROVIDER", "")
    assert model_module.make_model()["openrouter_provider"] is None


def test_model_sees_only_the_last_turns_but_history_keeps_all():
    SEEN.clear()
    turns = MAX_TURNS + 2
    agent = build_agent(
        RecordingModel(messages=iter([AIMessage(f"r{i}") for i in range(turns)])), None, [], InMemorySaver()
    )
    config, ctx = {"configurable": {"thread_id": "t"}}, ChatContext(owner="o", name="u")
    for i in range(turns):
        agent.invoke({"messages": [("user", f"q{i}")]}, config, context=ctx)
    sent = SEEN[-1]
    assert [m.text for m in sent if m.type == "human"] == [f"q{i}" for i in range(turns - MAX_TURNS, turns)]
    assert sent[0].type == "human"  # starts on a user message, never mid tool call
    assert len(agent.get_state(config).values["messages"]) == 2 * turns  # nothing deleted from history
