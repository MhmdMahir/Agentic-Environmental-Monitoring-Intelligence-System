from datetime import datetime
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from psycopg.rows import dict_row
from pydantic import BaseModel, Field, StringConstraints, field_validator

from src.admin.deps import org_admin
from src.chatbot.config import chatbot_settings

router = APIRouter(prefix="/inventory", tags=["inventory"])

Status = Literal["active", "inactive"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

# WHERE fragments that only match rows under the caller's company (%(cid)s).
LOC = "company_id = %(cid)s"
DEV = f"location_id IN (SELECT location_id FROM location WHERE {LOC})"
SEN = f"device_id IN (SELECT device_id FROM device WHERE {DEV})"


def rows(sql: str, params: dict) -> list[dict]:
    with psycopg.connect(chatbot_settings.DATABASE_URL, row_factory=dict_row) as conn:
        try:
            return conn.execute(sql, params).fetchall()
        except psycopg.errors.UniqueViolation:
            raise HTTPException(409, "Already exists")


def row(sql: str, params: dict) -> dict:
    found = rows(sql, params)
    if not found:
        raise HTTPException(404, "Not found")
    return found[0]


def company_id(user: dict = Depends(org_admin)) -> int:
    found = rows("SELECT company_id FROM company WHERE casdoor_org = %(org)s", {"org": user["owner"]})
    if not found:
        raise HTTPException(403, "No company for this org")
    return found[0]["company_id"]


def require(table: str, key: str, scope: str, id: int, cid: int) -> None:
    row(f"SELECT 1 FROM {table} WHERE {key} = %(id)s AND {scope}", {"id": id, "cid": cid})


def create(table: str, extra: dict, body: BaseModel) -> dict:
    d = {**body.model_dump(), **extra}
    cols = ", ".join(d)
    vals = ", ".join(f"%({k})s" for k in d)
    return row(f"INSERT INTO {table} ({cols}) VALUES ({vals}) RETURNING *", d)


def update(table: str, key: str, scope: str, id: int, cid: int, body: BaseModel) -> dict:
    d = body.model_dump()
    sets = ", ".join(f"{k} = %({k})s" for k in d)
    return row(
        f"UPDATE {table} SET {sets} WHERE {key} = %(id)s AND {scope} RETURNING *",
        {**d, "id": id, "cid": cid},
    )


def deactivate(table: str, key: str, scope: str, id: int, cid: int) -> dict:
    return row(
        f"UPDATE {table} SET status = 'inactive' WHERE {key} = %(id)s AND {scope} RETURNING *",
        {"id": id, "cid": cid},
    )


class LocationIn(BaseModel):
    location_name: Name
    address: str | None = None
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    description: str | None = None
    status: Status = "active"


class DeviceIn(BaseModel):
    device_name: Name
    serial_no: str | None = None
    device_type: str | None = None
    firmware_version: str | None = None
    installation_date: datetime | None = None
    status: Status = "active"

    @field_validator("serial_no", mode="before")
    @classmethod
    def blank_serial_is_none(cls, v):
        # serial_no is UNIQUE; "" from a form would collide with every other blank.
        return (v.strip() or None) if isinstance(v, str) else v


class SensorIn(BaseModel):
    sensor_name: Name
    sensor_type: Name
    unit: str | None = None
    calibration_date: datetime | None = None
    status: Status = "active"


@router.get("/locations")
def list_locations(cid: int = Depends(company_id)):
    return rows(f"SELECT * FROM location WHERE {LOC} ORDER BY location_id", {"cid": cid})


@router.post("/locations", status_code=201)
def add_location(body: LocationIn, cid: int = Depends(company_id)):
    return create("location", {"company_id": cid}, body)


@router.put("/locations/{loc_id}")
def edit_location(loc_id: int, body: LocationIn, cid: int = Depends(company_id)):
    return update("location", "location_id", LOC, loc_id, cid, body)


@router.delete("/locations/{loc_id}")
def drop_location(loc_id: int, cid: int = Depends(company_id)):
    return deactivate("location", "location_id", LOC, loc_id, cid)


@router.get("/locations/{loc_id}/devices")
def list_devices(loc_id: int, cid: int = Depends(company_id)):
    require("location", "location_id", LOC, loc_id, cid)
    return rows("SELECT * FROM device WHERE location_id = %(id)s ORDER BY device_id", {"id": loc_id})


@router.post("/locations/{loc_id}/devices", status_code=201)
def add_device(loc_id: int, body: DeviceIn, cid: int = Depends(company_id)):
    require("location", "location_id", LOC, loc_id, cid)
    return create("device", {"location_id": loc_id}, body)


@router.put("/devices/{dev_id}")
def edit_device(dev_id: int, body: DeviceIn, cid: int = Depends(company_id)):
    return update("device", "device_id", DEV, dev_id, cid, body)


@router.delete("/devices/{dev_id}")
def drop_device(dev_id: int, cid: int = Depends(company_id)):
    return deactivate("device", "device_id", DEV, dev_id, cid)


@router.get("/devices/{dev_id}/sensors")
def list_sensors(dev_id: int, cid: int = Depends(company_id)):
    require("device", "device_id", DEV, dev_id, cid)
    return rows("SELECT * FROM sensor WHERE device_id = %(id)s ORDER BY sensor_id", {"id": dev_id})


@router.post("/devices/{dev_id}/sensors", status_code=201)
def add_sensor(dev_id: int, body: SensorIn, cid: int = Depends(company_id)):
    require("device", "device_id", DEV, dev_id, cid)
    return create("sensor", {"device_id": dev_id}, body)


@router.put("/sensors/{sen_id}")
def edit_sensor(sen_id: int, body: SensorIn, cid: int = Depends(company_id)):
    return update("sensor", "sensor_id", SEN, sen_id, cid, body)


@router.delete("/sensors/{sen_id}")
def drop_sensor(sen_id: int, cid: int = Depends(company_id)):
    return deactivate("sensor", "sensor_id", SEN, sen_id, cid)
