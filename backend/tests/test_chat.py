import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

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
    app.dependency_overrides[current_user] = lambda: {"owner": "org", "name": "u"}
    yield
    app.dependency_overrides.clear()


def test_chat_uses_per_user_thread(monkeypatch):
    agent = FakeAgent()
    monkeypatch.setattr(chat_router, "_agent", lambda: agent)
    r = client.post("/chat", json={"message": "what tables?"})
    assert r.json() == {"reply": "There are tables."}
    assert agent.seen[1] == {"configurable": {"thread_id": "org/u"}}


def test_schema_tool(monkeypatch):
    class Conn:  # stands in for Postgres so the test needs no database
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def execute(self, q): return type("R", (), {"fetchall": lambda self: [("sensor", "sensor_id", "integer", "NO")]})()

    monkeypatch.setattr(tools.psycopg, "connect", lambda url: Conn())
    assert "sensor_id integer NOT NULL" in tools.get_database_schema.invoke({})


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
    assert out == {"name": "u", "displayName": "U", "email": "u@x.com", "phone": "123", "roles": ["viewer"]}
