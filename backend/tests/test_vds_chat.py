import psycopg
import pytest
from fastapi.testclient import TestClient
from vds_fixture import make_long_csv

from src.auth.dependencies import current_user
from src.chatbot.config import chatbot_settings
from src.main import app
from src.vds import router as vds_router
from vds.datamap import DataMap
from vds.hypothesis import Request

client = TestClient(app)
ORG = "t-vds"
LONG = DataMap(time_column="datetime_utc", group_column="station_name", layout="long",
               long_name_column="parameter", long_value_column="value")


@pytest.fixture(autouse=True)
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(vds_router.settings, "VDS_DATA_PATH", make_long_csv(tmp_path / "l.csv"))
    monkeypatch.setattr(vds_router.settings, "VDS_OUT_DIR", tmp_path / "out")
    with psycopg.connect(chatbot_settings.DATABASE_URL, autocommit=True) as conn:
        conn.execute("DELETE FROM vds_chat WHERE owner = %s", (ORG,))
        login()
        yield
        conn.execute("DELETE FROM vds_chat WHERE owner = %s", (ORG,))
    app.dependency_overrides.clear()


def login(name="alice", roles=("role_viewer", "feature_chatbot")):
    app.dependency_overrides[current_user] = lambda: {"owner": ORG, "name": name, "roles": list(roles)}


def script(*objs):
    """Fake AI: returns objs in order, fails the test if called more often than scripted."""
    it = iter(objs)

    def ask(prompt, schema):
        obj = next(it, None)
        assert obj is not None, f"unexpected AI call for {schema.__name__}"
        return obj
    app.dependency_overrides[vds_router.get_ask] = lambda: ask


def new_chat() -> str:
    return client.post("/vds/chats").json()["id"]


def test_create_list_get_empty():
    cid = new_chat()
    assert [c["id"] for c in client.get("/vds/chats").json()] == [cid]
    assert client.get(f"/vds/chats/{cid}").json() == {"id": cid, "title": "", "state": "new", "messages": []}


def test_conversation_persists_and_restores():
    cid = new_chat()
    script(LONG, Request(target="pm25"))
    r = client.post(f"/vds/chats/{cid}/messages", json={"text": "forecast pm25"}).json()
    assert r["state"] == "asked" and "1." in r["reply"]
    script(Request(target="pm25", groups=["A"], horizon="24h", tolerance=3.0))  # no DataMap: restored from DB
    r = client.post(f"/vds/chats/{cid}/messages", json={"text": "A, 24h, within 3"}).json()
    assert r["state"] == "review" and "We believe" in r["reply"]
    chat = client.get(f"/vds/chats/{cid}").json()
    assert chat["title"] == "forecast pm25" and chat["state"] == "review"
    assert [m["role"] for m in chat["messages"]] == ["user", "assistant", "user", "assistant"]
    assert client.get("/vds/chats").json()[0]["title"] == "forecast pm25"


def test_other_user_gets_404():
    cid = new_chat()
    login(name="bob")
    script()
    assert client.get(f"/vds/chats/{cid}").status_code == 404
    assert client.post(f"/vds/chats/{cid}/messages", json={"text": "hi"}).status_code == 404
    assert client.delete(f"/vds/chats/{cid}").status_code == 404
    assert client.get("/vds/chats").json() == []


def test_delete():
    cid = new_chat()
    assert client.delete(f"/vds/chats/{cid}").status_code == 204
    assert client.get(f"/vds/chats/{cid}").status_code == 404


def test_done_chat_409():
    cid = new_chat()
    script(LONG, Request(target="pm25", groups=["A"], horizon="24h", tolerance=3.0),
           Request(target="pm25", groups=["A"], horizon="24h", tolerance=3.0, approved=True))
    client.post(f"/vds/chats/{cid}/messages", json={"text": "pm25 at A 24h within 3"})
    r = client.post(f"/vds/chats/{cid}/messages", json={"text": "looks good"}).json()
    assert r["state"] == "done" and "Saved" in r["reply"]
    assert client.post(f"/vds/chats/{cid}/messages", json={"text": "more"}).status_code == 409


def test_agent_error_502_keeps_chat_new():
    cid = new_chat()

    def broken(prompt, schema):
        raise RuntimeError("provider down")
    app.dependency_overrides[vds_router.get_ask] = lambda: broken
    assert client.post(f"/vds/chats/{cid}/messages", json={"text": "pm25"}).status_code == 502
    chat = client.get(f"/vds/chats/{cid}").json()
    assert chat["messages"] == [] and chat["state"] == "new"
    script(LONG, Request(target="pm25"))  # retry starts from scratch: the data map is read again
    assert client.post(f"/vds/chats/{cid}/messages", json={"text": "pm25"}).json()["state"] == "asked"


def test_no_chatbot_access_403():
    login(roles=("role_viewer",))
    assert client.get("/vds/chats").status_code == 403


def test_bad_id_404():
    assert client.get("/vds/chats/not-a-uuid").status_code == 404


def test_no_db_lock_during_ai_and_concurrent_edit_409():
    """Another tab saves while the AI is thinking: the row must not be locked, and the stale write must lose."""
    cid = new_chat()

    def other_tab_writes(prompt, schema):
        with psycopg.connect(chatbot_settings.DATABASE_URL, autocommit=True) as conn:
            conn.execute("SET lock_timeout = '1s'")
            conn.execute("UPDATE vds_chat SET title = 'other tab', updated_at = now() WHERE id = %s", (cid,))
        return LONG if schema is DataMap else Request(target="pm25")
    app.dependency_overrides[vds_router.get_ask] = lambda: other_tab_writes
    r = client.post(f"/vds/chats/{cid}/messages", json={"text": "pm25"})
    assert r.status_code == 409
    chat = client.get(f"/vds/chats/{cid}").json()
    assert chat["title"] == "other tab" and chat["messages"] == []


def test_missing_data_file_503(monkeypatch, tmp_path):
    monkeypatch.setattr(vds_router.settings, "VDS_DATA_PATH", tmp_path / "nope.csv")
    cid = new_chat()
    script()
    r = client.post(f"/vds/chats/{cid}/messages", json={"text": "pm25"})
    assert r.status_code == 503 and "VDS_DATA_PATH" in r.json()["detail"]
