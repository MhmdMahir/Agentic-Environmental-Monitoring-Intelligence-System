import psycopg
import pytest
from fastapi.testclient import TestClient

from src.auth.dependencies import current_user
from src.chatbot.config import chatbot_settings
from src.company import settings
from src.main import app

client = TestClient(app)
A, B = "t-inv-a", "t-inv-b"


def wipe(conn, ids):
    co = "SELECT company_id FROM company WHERE company_id = ANY(%s)"
    loc = f"SELECT location_id FROM location WHERE company_id IN ({co})"
    dev = f"SELECT device_id FROM device WHERE location_id IN ({loc})"
    conn.execute(f"DELETE FROM sensor WHERE device_id IN ({dev})", (ids,))
    conn.execute(f"DELETE FROM device WHERE location_id IN ({loc})", (ids,))
    conn.execute(f"DELETE FROM location WHERE company_id IN ({co})", (ids,))
    conn.execute("DELETE FROM company WHERE company_id = ANY(%s)", (ids,))


@pytest.fixture(autouse=True)
def db(monkeypatch):
    with psycopg.connect(chatbot_settings.DATABASE_URL, autocommit=True) as conn:
        cid = {}
        monkeypatch.setattr(settings, "COMPANY_BY_ORG", cid)
        for org in (A, B):
            cid[org] = conn.execute(
                "INSERT INTO company (company_name) VALUES (%s) RETURNING company_id", (org,)
            ).fetchone()[0]
        yield
        wipe(conn, list(cid.values()))
    app.dependency_overrides.clear()


def login(owner=A, admin=True):
    app.dependency_overrides[current_user] = lambda: {"owner": owner, "isAdmin": admin}


def mk_loc(org=A, **kw):
    login(org)
    r = client.post("/inventory/locations", json={"location_name": "Hall A", **kw})
    assert r.status_code == 201, r.text
    return r.json()


def mk_dev(loc, **kw):
    r = client.post(
        f"/inventory/locations/{loc['location_id']}/devices", json={"device_name": "D1", **kw}
    )
    return r


def test_requires_admin():
    login(admin=False)
    assert client.get("/inventory/locations").status_code == 403


def test_no_company_403():
    login("nobody")
    assert client.get("/inventory/locations").status_code == 403


def test_location_crud_and_reactivate():
    loc = mk_loc(address="1 Main St", latitude=1.5, longitude=103.8)
    assert loc["status"] == "active" and loc["latitude"] == 1.5
    assert [x["location_id"] for x in client.get("/inventory/locations").json()] == [
        loc["location_id"]
    ]
    r = client.put(
        f"/inventory/locations/{loc['location_id']}", json={"location_name": "Hall B"}
    )
    assert r.status_code == 200 and r.json()["location_name"] == "Hall B"
    r = client.delete(f"/inventory/locations/{loc['location_id']}")
    assert r.json()["status"] == "inactive"
    r = client.put(
        f"/inventory/locations/{loc['location_id']}",
        json={"location_name": "Hall B", "status": "active"},
    )
    assert r.json()["status"] == "active"


def test_other_company_gets_404():
    loc = mk_loc(A)
    dev = mk_dev(loc).json()
    sensor = client.post(
        f"/inventory/devices/{dev['device_id']}/sensors",
        json={"sensor_name": "S", "sensor_type": "temp"},
    ).json()
    login(B)
    assert client.get("/inventory/locations").json() == []
    lid, did, sid = loc["location_id"], dev["device_id"], sensor["sensor_id"]
    loc_body = {"location_name": "x"}
    dev_body = {"device_name": "x"}
    sen_body = {"sensor_name": "x", "sensor_type": "t"}
    for method, url, body in [
        ("put", f"/inventory/locations/{lid}", loc_body),
        ("delete", f"/inventory/locations/{lid}", None),
        ("get", f"/inventory/locations/{lid}/devices", None),
        ("post", f"/inventory/locations/{lid}/devices", dev_body),
        ("put", f"/inventory/devices/{did}", dev_body),
        ("delete", f"/inventory/devices/{did}", None),
        ("get", f"/inventory/devices/{did}/sensors", None),
        ("post", f"/inventory/devices/{did}/sensors", sen_body),
        ("put", f"/inventory/sensors/{sid}", sen_body),
        ("delete", f"/inventory/sensors/{sid}", None),
    ]:
        r = getattr(client, method)(url, **({"json": body} if body else {}))
        assert r.status_code == 404, (method, url, r.status_code)


@pytest.mark.parametrize(
    "body",
    [
        {"location_name": "   "},
        {"location_name": ""},
        {"location_name": "x", "latitude": 91},
        {"location_name": "x", "longitude": -181},
        {"location_name": "x", "status": "deleted"},
    ],
)
def test_validation(body):
    login()
    assert client.post("/inventory/locations", json=body).status_code == 422


def test_device_serial():
    loc = mk_loc()
    assert mk_dev(loc, serial_no="S1").status_code == 201
    assert mk_dev(loc, serial_no="S1").status_code == 409
    a, b = mk_dev(loc, serial_no=""), mk_dev(loc, serial_no="  ")
    assert a.status_code == b.status_code == 201
    assert a.json()["serial_no"] is None and b.json()["serial_no"] is None


def test_sensor_chain_deactivate_reactivate():
    dev = mk_dev(mk_loc()).json()
    r = client.post(
        f"/inventory/devices/{dev['device_id']}/sensors",
        json={"sensor_name": "Temp 1", "sensor_type": "temperature", "unit": "C"},
    )
    assert r.status_code == 201
    s = r.json()
    assert s["unit"] == "C" and s["status"] == "active"
    assert len(client.get(f"/inventory/devices/{dev['device_id']}/sensors").json()) == 1
    assert client.delete(f"/inventory/sensors/{s['sensor_id']}").json()["status"] == "inactive"
    r = client.put(
        f"/inventory/sensors/{s['sensor_id']}",
        json={"sensor_name": "Temp 1", "sensor_type": "temperature", "status": "active"},
    )
    assert r.json()["status"] == "active"


def test_sensor_requires_type():
    dev = mk_dev(mk_loc()).json()
    r = client.post(f"/inventory/devices/{dev['device_id']}/sensors", json={"sensor_name": "x"})
    assert r.status_code == 422
