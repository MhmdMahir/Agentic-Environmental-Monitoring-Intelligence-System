import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage

from src.auth.dependencies import current_user
from src.chatbot import router as chat_router, tools
from src.main import app

client = TestClient(app)


class FakeAgent:
    def invoke(self, input, config, context):
        self.seen = (input, config)
        return {"messages": [AIMessage("There are tables.")]}


@pytest.fixture(autouse=True)
def logged_in():
    app.dependency_overrides[current_user] = lambda: {"owner": "org", "name": "u", "isAdmin": True}
    yield
    app.dependency_overrides.clear()


def test_chat_uses_per_user_thread(monkeypatch):
    agent = FakeAgent()
    monkeypatch.setattr(chat_router, "_agent", lambda: agent)
    r = client.post("/chat", json={"message": "what tables?"})
    assert r.json() == {"reply": "There are tables."}
    assert agent.seen[1] == {"configurable": {"thread_id": "org/u"}}


def test_chat_id_gives_each_page_load_its_own_thread_under_the_user(monkeypatch):
    agent = FakeAgent()
    monkeypatch.setattr(chat_router, "_agent", lambda: agent)
    client.post("/chat", json={"message": "hi", "chat_id": "3f2b-9c"})
    assert agent.seen[1] == {"configurable": {"thread_id": "org/u/3f2b-9c"}}
    # Anything that could escape the user's prefix is rejected.
    assert client.post("/chat", json={"message": "hi", "chat_id": "../other/u"}).status_code == 422


class FakeStreamAgent:
    def stream(self, input, config, context, stream_mode, version):
        self.seen = (input, config, stream_mode, version)
        yield {"type": "messages", "ns": (), "data": (AIMessageChunk(content="Let me check. "), {})}
        yield {"type": "messages", "ns": (), "data": (AIMessageChunk(content="", tool_call_chunks=[{"name": "search_inventory", "args": '{"qu', "id": "c1", "index": 0}]), {})}
        yield {"type": "messages", "ns": (), "data": (ToolMessage(content='[{"location_name": "Lab"}]', tool_call_id="c1", name="search_inventory"), {})}
        yield {"type": "messages", "ns": (), "data": (AIMessageChunk(content="There is one lab."), {})}


def test_chat_stream_sends_only_model_text(monkeypatch):
    agent = FakeStreamAgent()
    monkeypatch.setattr(chat_router, "_agent", lambda: agent)
    r = client.post("/chat/stream", json={"message": "what labs?"})
    assert r.text == "Let me check. There is one lab."
    assert agent.seen == (
        {"messages": [("user", "what labs?")]},
        {"configurable": {"thread_id": "org/u"}},
        "messages",
        "v2",
    )


def test_schema_tool(monkeypatch):
    class Conn:  # stands in for Postgres so the test needs no database
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def execute(self, q):
            row = {"table_name": "sensor", "column_name": "sensor_id", "data_type": "integer", "is_nullable": "NO"}
            return type("R", (), {"fetchall": lambda self: [row]})()

    monkeypatch.setattr(tools, "get_pool", lambda: type("P", (), {"connection": lambda self: Conn()})())
    assert "sensor_id integer NOT NULL" in tools.get_database_schema.invoke({})


@pytest.mark.parametrize("path", ["/chat", "/chat/stream"])
def test_chat_forbidden_without_operator_role(path):
    app.dependency_overrides[current_user] = lambda: {"owner": "org", "name": "u", "roles": ["role_viewer"]}
    assert client.post(path, json={"message": "hi"}).status_code == 403


def test_chat_allows_viewer_with_chatbot_feature(monkeypatch):
    monkeypatch.setattr(chat_router, "_agent", lambda: FakeAgent())
    app.dependency_overrides[current_user] = lambda: {"owner": "org", "name": "u", "roles": ["role_viewer", "feature_chatbot"]}
    assert client.post("/chat", json={"message": "hi"}).status_code == 200


def test_chat_allows_operator_role(monkeypatch):
    monkeypatch.setattr(chat_router, "_agent", lambda: FakeAgent())
    app.dependency_overrides[current_user] = lambda: {"owner": "org", "name": "u", "roles": ["role_operator"]}
    assert client.post("/chat", json={"message": "hi"}).status_code == 200


def test_chat_requires_login():
    app.dependency_overrides.clear()
    assert client.post("/chat", json={"message": "hi"}).status_code == 401


def test_profile_tool_is_scoped_to_context_and_hides_secrets(monkeypatch):
    class U:
        name, displayName, email, phone = "u", "U", "u@x.com", "123"
        password = "hash"

    class S:
        def get_user(self, name):
            assert name == "u"
            return U()

        def get_user_roles(self, name):
            return [type("R", (), {"name": "viewer"})()]

    monkeypatch.setattr(tools, "org_sdk", lambda org: S() if org == "org" else None)
    out = tools.get_my_profile.func(runtime=type("RT", (), {"context": tools.ChatContext("org", "u")})())
    assert out == {"name": "u", "displayName": "U", "email": "u@x.com", "roles": ["viewer"]}


def _through_company_prompt(monkeypatch, *contexts):
    """Run company_prompt once per context; return the system_message each handler call saw."""
    from types import SimpleNamespace

    from langchain.agents.middleware import ModelRequest

    from src.chatbot import model
    from src.chatbot.tools import ChatContext

    it = iter(contexts)
    monkeypatch.setattr(model, "company_context", lambda owner: next(it))
    seen = []
    for _ in contexts:
        req = ModelRequest(model=None, messages=[], runtime=SimpleNamespace(context=ChatContext(owner="o", name="u")))
        model.company_prompt.wrap_model_call(req, lambda r: seen.append(r.system_message))
    return seen


def test_company_prompt_sets_system_message(monkeypatch):
    assert [m.text for m in _through_company_prompt(monkeypatch, "CTX")] == ["CTX"]


def test_company_prompt_skips_empty(monkeypatch):
    assert _through_company_prompt(monkeypatch, "") == [None]


def test_company_prompt_reads_each_call(monkeypatch):
    assert [m.text for m in _through_company_prompt(monkeypatch, "A", "B")] == ["A", "B"]
