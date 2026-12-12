"""PostgreSQL integration tests using only fields from 001_init.sql."""
import psycopg
import pytest
from fastapi.testclient import TestClient

from src.auth.dependencies import current_user
from src.chatbot.config import chatbot_settings
from src.company import settings
from src.main import app
from src.monitoring import router

client = TestClient(app)


@pytest.fixture
def inventory(monkeypatch):
    with psycopg.connect(chatbot_settings.DATABASE_URL, autocommit=True) as conn:
        def insert(sql, *args):
            return conn.execute(sql, args).fetchone()[0]

        # Company names need not be unique. Only the verified mapping grants access.
        companies = [insert("INSERT INTO company(company_name) VALUES ('Lab') RETURNING company_id")
                     for _ in range(2)]
        monkeypatch.setattr(settings, "COMPANY_BY_ORG", {"lab": companies[0]})
        monkeypatch.setitem(app.dependency_overrides, current_user, lambda: {"owner": "lab", "isAdmin": True})
        sensors, devices, locations = [], [], []
        try:
            for cid in companies:
                loc = insert("INSERT INTO location(company_id,location_name) VALUES (%s,'Room') RETURNING location_id", cid)
                locations.append(loc)
                dev = insert("INSERT INTO device(location_id,device_name) VALUES (%s,'Rack') RETURNING device_id", loc)
                devices.append(dev)
                for kind, unit in [('offset', 'V'), ('vibration', None), ('empty', None)]:
                    sensors.append(insert(
                        "INSERT INTO sensor(device_id,sensor_name,sensor_type,unit) VALUES (%s,%s,%s,%s) RETURNING sensor_id",
                        dev, kind, kind, unit,
                    ))
                conn.execute("""
                    INSERT INTO sensor_reading(sensor_id,recorded_at,value,unit,timeframe) VALUES
                    (%s,'2026-03-01 10:00Z',-2,NULL,NULL),
                    (%s,'2026-03-01 10:00:02.000001Z',4,'V',NULL),
                    (%s,'2026-03-01 10:00:02.000002Z',9,'mV',NULL),
                    (%s,'2026-03-01 10:01Z','NaN',NULL,NULL),
                    (%s,'2026-03-01 10:00Z',0,NULL,'raw'),
                    (%s,'2026-03-01 10:00Z',1,NULL,'raw')
                """, [sensors[-3]] * 4 + [sensors[-2]] * 2)
            yield sensors
        finally:
            conn.execute("DELETE FROM sensor_reading WHERE sensor_id=ANY(%s)", (sensors,))
            conn.execute("DELETE FROM sensor WHERE sensor_id=ANY(%s)", (sensors,))
            conn.execute("DELETE FROM device WHERE device_id=ANY(%s)", (devices,))
            conn.execute("DELETE FROM location WHERE location_id=ANY(%s)", (locations,))
            conn.execute("DELETE FROM company WHERE company_id=ANY(%s)", (companies,))


def test_catalog_and_replay(inventory):
    a, b, empty = inventory[:3]
    assert client.get("/monitoring/summary").json() == dict(locations=1, devices=1, sensors=3, readings=5)
    location, = client.get("/monitoring/locations").json()
    assert location["latitude"] is None
    catalog = client.get("/monitoring/sensors", params={"location_id": location["location_id"]}).json()
    assert {s["sensor_id"] for s in catalog} == {a, b, empty}
    result = client.get("/monitoring/history", params={"sensor_id": [a,b]}).json()
    assert [r["value"] for r in result["readings"]] == [-2, 0, 1, 4, 9]
    assert result["statistics"][0] == dict(sensor_id=a, unit="V", timeframe=None, count=2,
                                            minimum=-2, maximum=4, average=1)
    assert len(result["statistics"]) == 3
    assert result["statistics"][1]["unit"] is None
    assert client.get(f"/monitoring/readings?sensor_id={empty}").json()["readings"] == []


def test_bounds_and_limits(inventory, monkeypatch):
    path = f"/monitoring/history?sensor_id={inventory[0]}"
    point = "2026-03-01T10:00:02.000001Z"
    body = client.get(path + f"&start={point}&end={point}").json()
    assert [r["value"] for r in body["readings"]] == [4]
    assert client.get(path + "&start=2026-03-01T09:00").status_code == 422
    assert client.get(path + "&start=2026-03-02T00:00Z&end=2026-03-01T00:00Z").status_code == 422
    assert client.get(path + "&hours=0").status_code == 422
    assert client.get(path + "&sensor_id=0").status_code == 422
    monkeypatch.setattr(router, "MAX_ROWS", 2)
    assert client.get(path).status_code == 413


def test_company_isolation(inventory):
    a, other = inventory[0], inventory[3]
    assert client.get(f"/monitoring/readings?sensor_id={other}").status_code == 404
    assert client.get(f"/monitoring/history?sensor_id={a}&sensor_id={other}").status_code == 404
    for owner, admin in [("lab", False), ("unmapped", True)]:
        app.dependency_overrides[current_user] = lambda: {"owner": owner, "isAdmin": admin}
        assert client.get("/monitoring/summary").status_code == 403


def test_anonymous():
    assert client.get("/monitoring/summary").status_code == 401
