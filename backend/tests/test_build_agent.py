from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from src.chatbot.model import TOOLS, build_agent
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


def test_make_model_passes_thinking_budget_through(monkeypatch):
    from src.chatbot import model as model_module

    monkeypatch.setattr(model_module, "ChatGoogleGenerativeAI", lambda **kw: kw)
    assert model_module.make_model()["thinking_budget"] is None  # default: app behaviour unchanged
    assert model_module.make_model(thinking_budget=0)["thinking_budget"] == 0
