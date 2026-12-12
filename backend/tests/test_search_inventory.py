import psycopg
import pytest

from src.chatbot import model
from src.chatbot.config import chatbot_settings
from src.company import settings
from src.chatbot.tools import ChatContext, search_inventory

A, B = "t-search-a", "t-search-b"


def wipe(conn, ids):
    co = "SELECT company_id FROM company WHERE company_id = ANY(%s)"
    loc = f"SELECT location_id FROM location WHERE company_id IN ({co})"
    dev = f"SELECT device_id FROM device WHERE location_id IN ({loc})"
    conn.execute(f"DELETE FROM sensor WHERE device_id IN ({dev})", (ids,))
    conn.execute(f"DELETE FROM device WHERE location_id IN ({loc})", (ids,))
    conn.execute(f"DELETE FROM location WHERE company_id IN ({co})", (ids,))
    conn.execute("DELETE FROM company WHERE company_id = ANY(%s)", (ids,))


def add_location(conn, cid, name, address=None, status="active"):
    return conn.execute(
        "INSERT INTO location (company_id, location_name, address, status) "
        "VALUES (%s, %s, %s, %s) RETURNING location_id",
        (cid, name, address, status),
    ).fetchone()[0]


def add_device(conn, lid, name, serial, dtype, status="active"):
    return conn.execute(
        "INSERT INTO device (location_id, device_name, serial_no, device_type, status) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING device_id",
        (lid, name, serial, dtype, status),
    ).fetchone()[0]


def add_sensor(conn, did, name, stype, unit, status="active"):
    conn.execute(
        "INSERT INTO sensor (device_id, sensor_name, sensor_type, unit, status) "
        "VALUES (%s, %s, %s, %s, %s)",
        (did, name, stype, unit, status),
    )


@pytest.fixture(autouse=True)
def inventory(monkeypatch):
    with psycopg.connect(chatbot_settings.DATABASE_URL, autocommit=True) as conn:
        cid = {}
        monkeypatch.setattr(settings, "COMPANY_BY_ORG", cid)
        for org in (A, B):
            cid[org] = conn.execute(
                "INSERT INTO company (company_name) VALUES (%s) RETURNING company_id", (org,)
            ).fetchone()[0]
        hall = add_location(conn, cid[A], "Hall A", "1 Main St")
        d1 = add_device(conn, hall, "D1", "t-search-sn-1", "gateway")
        add_sensor(conn, d1, "Temp 1", "temperature", "C")
        add_sensor(conn, d1, "Hum 1", "humidity", "%")
        add_sensor(conn, d1, "Old", "temperature", "C", status="inactive")
        d2 = add_device(conn, hall, "D2", "t-search-sn-2", "logger", status="inactive")
        add_sensor(conn, d2, "Temp 2", "temperature", "C")
        dock = add_location(conn, cid[A], "Warehouse", "9 Dock Rd")
        d3 = add_device(conn, dock, "D3", "t-search-sn-3", "gateway")
        add_sensor(conn, d3, "Pressure 1", "pressure", "bar")
        gone = add_location(conn, cid[A], "Old Wing", None, status="inactive")
        d4 = add_device(conn, gone, "D4", "t-search-sn-4", "gateway")
        add_sensor(conn, d4, "Temp 9", "temperature", "C")
        other = add_location(conn, cid[B], "Hall A", "2 Side St")
        d5 = add_device(conn, other, "B1", "t-search-sn-5", "gateway")
        add_sensor(conn, d5, "Temp B", "temperature", "C")
        yield
        wipe(conn, list(cid.values()))


def search(org, query):
    runtime = type("RT", (), {"context": ChatContext(org, "u")})()
    return search_inventory.func(query=query, runtime=runtime)


def test_sensor_match_shows_chain_with_only_that_sensor():
    assert search(A, "pressure") == [
        {
            "location_name": "Warehouse",
            "address": "9 Dock Rd",
            "devices": [
                {
                    "device_name": "D3",
                    "serial_no": "t-search-sn-3",
                    "device_type": "gateway",
                    "sensors": [{"sensor_name": "Pressure 1", "sensor_type": "pressure", "unit": "bar"}],
                }
            ],
        }
    ]


def test_device_match_shows_all_its_active_sensors():
    assert search(A, "t-search-sn-1") == [
        {
            "location_name": "Hall A",
            "address": "1 Main St",
            "devices": [
                {
                    "device_name": "D1",
                    "serial_no": "t-search-sn-1",
                    "device_type": "gateway",
                    "sensors": [
                        {"sensor_name": "Temp 1", "sensor_type": "temperature", "unit": "C"},
                        {"sensor_name": "Hum 1", "sensor_type": "humidity", "unit": "%"},
                    ],
                }
            ],
        }
    ]


def test_location_name_match_shows_all_active_devices_and_sensors():
    assert search(A, "hall a") == [
        {
            "location_name": "Hall A",
            "address": "1 Main St",
            "devices": [
                {
                    "device_name": "D1",
                    "serial_no": "t-search-sn-1",
                    "device_type": "gateway",
                    "sensors": [
                        {"sensor_name": "Temp 1", "sensor_type": "temperature", "unit": "C"},
                        {"sensor_name": "Hum 1", "sensor_type": "humidity", "unit": "%"},
                    ],
                }
            ],
        }
    ]


def test_location_address_match_counts():
    result = search(A, "dock")
    assert [loc["location_name"] for loc in result] == ["Warehouse"]


def test_inactive_rows_are_left_out():
    # "Old" (inactive sensor), "Temp 2" (under inactive device) and "Temp 9"
    # (under inactive location) all match "temp" but must not appear.
    assert search(A, "temp") == [
        {
            "location_name": "Hall A",
            "address": "1 Main St",
            "devices": [
                {
                    "device_name": "D1",
                    "serial_no": "t-search-sn-1",
                    "device_type": "gateway",
                    "sensors": [{"sensor_name": "Temp 1", "sensor_type": "temperature", "unit": "C"}],
                }
            ],
        }
    ]


def test_search_is_scoped_to_callers_company():
    assert search(B, "temp") == [
        {
            "location_name": "Hall A",
            "address": "2 Side St",
            "devices": [
                {
                    "device_name": "B1",
                    "serial_no": "t-search-sn-5",
                    "device_type": "gateway",
                    "sensors": [{"sensor_name": "Temp B", "sensor_type": "temperature", "unit": "C"}],
                }
            ],
        }
    ]


def test_no_match_returns_empty_list():
    assert search(A, "zzz") == []


def test_no_company_for_login():
    assert search("t-search-none", "temp") == "No company for this org"


def test_blank_query_lists_all_active_inventory_of_this_company_only():
    # "List everything" has no keyword; the model used to guess "a", "e", "i" to get it.
    result = search(A, "   ")
    assert [loc["location_name"] for loc in result] == ["Hall A", "Warehouse"]  # no inactive "Old Wing"
    assert [d["device_name"] for d in result[0]["devices"]] == ["D1"]  # no inactive D2
    assert [s["sensor_name"] for s in result[0]["devices"][0]["sensors"]] == ["Temp 1", "Hum 1"]
    assert "Temp B" not in str(result)  # other company's sensor


def test_tool_is_registered_on_agent(monkeypatch):
    captured = {}
    monkeypatch.setattr(model, "create_agent", lambda llm, tools, **kw: captured.setdefault("tools", tools))
    monkeypatch.setattr(model, "ChatGoogleGenerativeAI", lambda **kw: None)
    monkeypatch.setattr(model, "ConnectionPool", lambda *a, **kw: None)
    monkeypatch.setattr(model, "PostgresSaver", lambda pool: type("S", (), {"setup": lambda self: None})())
    model.get_agent.cache_clear()
    try:
        model.get_agent()
    finally:
        model.get_agent.cache_clear()
    assert search_inventory in captured["tools"]
