import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from src.auth.dependencies import current_user
from src.chatbot import router as chat_router, tools
from src.main import app

client = TestClient(app)


class FakeModel:
    """Asks for the schema tool once, then answers."""

    def __init__(self):
        self.calls = 0

    def invoke(self, messages):
        self.calls += 1
        if self.calls == 1:
            return AIMessage("", tool_calls=[{"name": "get_database_schema", "args": {}, "id": "1"}])
        assert messages[-1].name == "get_database_schema"  # tool result was fed back
        return AIMessage("There are tables.")


@pytest.fixture(autouse=True)
def logged_in():
    app.dependency_overrides[current_user] = lambda: {"name": "u"}
    yield
    app.dependency_overrides.clear()


def test_chat_runs_tool_loop(monkeypatch):
    monkeypatch.setattr(chat_router, "_model", FakeModel)
    class Conn:  # stands in for Postgres so the test needs no database
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def execute(self, q): return type("R", (), {"fetchall": lambda self: [("sensor", "sensor_id", "integer", "NO")]})()

    monkeypatch.setattr(tools.psycopg, "connect", lambda url: Conn())
    r = client.post("/chat", json={"message": "what tables?"})
    assert r.json() == {"reply": "There are tables."}


def test_chat_requires_login():
    app.dependency_overrides.clear()
    assert client.post("/chat", json={"message": "hi"}).status_code == 401
