"""Read-only monitoring across all data sources in a verified company."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import mean
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime

from src.db import get_pool
from src.inventory.router import company_id

router = APIRouter(prefix="/monitoring", tags=["monitoring"])
Company = Annotated[int, Depends(company_id)]
SensorId = Annotated[int, Query(gt=0, le=2147483647)]
MAX_ROWS = 20000

# Exclude PostgreSQL's NaN and infinities before JSON serialization or aggregation.
VALID = """r.value > '-Infinity' AND r.value < 'Infinity'
           AND r.recorded_at >= '0001-01-01 00:00:00+00'
           AND r.recorded_at < '10000-01-01 00:00:00+00'"""
SCOPE = """
    FROM sensor s JOIN device d USING (device_id)
    JOIN location l USING (location_id)
"""
FIELDS = """s.sensor_id, s.sensor_type, s.sensor_name, s.unit,
            d.device_id, d.device_name, l.location_id, l.location_name"""


def fetch_all(sql: str, params: dict):
    with get_pool().connection() as conn:
        return conn.execute(sql, params).fetchall()


@router.get("/summary")
def monitoring_summary(cid: Company):
    """Company-wide inventory totals, including empty locations and devices."""
    return fetch_all(f"""
        SELECT count(DISTINCT l.location_id) AS locations,
               count(DISTINCT d.device_id) AS devices,
               count(DISTINCT s.sensor_id) AS sensors, coalesce(sum(n), 0)::bigint AS readings
        FROM location l LEFT JOIN device d USING (location_id)
        LEFT JOIN sensor s USING (device_id)
        LEFT JOIN LATERAL (
            SELECT count(*) AS n FROM sensor_reading r WHERE r.sensor_id=s.sensor_id AND {VALID}
        ) counts ON true
        WHERE l.company_id = %(cid)s
    """, {"cid": cid})[0]


@router.get("/locations")
def monitoring_locations(cid: Company):
    return fetch_all(f"""
        SELECT l.location_id, l.location_name, l.latitude, l.longitude,
               count(s.sensor_id) AS sensor_count, max(last_sample.t) AS latest_reading
        FROM location l LEFT JOIN device d USING (location_id)
        LEFT JOIN sensor s USING (device_id)
        LEFT JOIN LATERAL (
            SELECT max(r.recorded_at) AS t FROM sensor_reading r
            WHERE r.sensor_id=s.sensor_id AND {VALID}
        ) last_sample ON true
        WHERE l.company_id = %(cid)s
        GROUP BY l.location_id ORDER BY l.location_name, l.location_id
    """, {"cid": cid})


@router.get("/sensors")
def monitoring_sensors(cid: Company, location_id: int | None = Query(None, gt=0, le=2147483647)):
    """Discover parameters, devices and available date bounds, optionally by location."""
    return fetch_all(f"""
        SELECT {FIELDS}, count(r.reading_id) AS reading_count,
               min(r.recorded_at) AS first_reading, max(r.recorded_at) AS latest_reading
        {SCOPE}
        LEFT JOIN sensor_reading r ON r.sensor_id=s.sensor_id AND {VALID}
        WHERE l.company_id = %(cid)s AND (%(location)s::int IS NULL OR l.location_id = %(location)s)
        GROUP BY s.sensor_id, d.device_id, l.location_id
        ORDER BY l.location_name, d.device_name, s.sensor_type, s.sensor_id
    """, {"cid": cid, "location": location_id})


def series_statistics(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["sensor_id"], row["unit"], row["timeframe"]].append(row["value"])
    return [
        dict(sensor_id=sid, unit=unit, timeframe=frame, count=len(values),
             minimum=min(values), maximum=max(values), average=mean(values))
        for (sid, unit, frame), values in groups.items()
    ]


def history(cid: int, ids: list[int], start: datetime | None, end: datetime | None, hours: int):
    if start and end and start > end:
        raise HTTPException(422, "Start must be at or before end")
    params = {"cid": cid, "ids": ids}
    sensors = fetch_all(f"""
        SELECT {FIELDS}, (
            SELECT max(r.recorded_at) FROM sensor_reading r
            WHERE r.sensor_id=s.sensor_id AND {VALID}
        ) AS latest_recorded_at
        {SCOPE}
        WHERE l.company_id = %(cid)s AND s.sensor_id = ANY(%(ids)s)
        ORDER BY s.sensor_id
    """, params)
    if len(sensors) != len(set(ids)):
        raise HTTPException(404, "Sensor not found")
    if end is None:
        end = max((s["latest_recorded_at"] for s in sensors if s["latest_recorded_at"]), default=None)
    # Explicit bounds are inclusive. Relative windows keep the original (end - hours, end] semantics.
    inclusive = start is not None
    if end and not start:
        try:
            start = end - timedelta(hours=hours)
        except OverflowError:
            start = datetime.min.replace(tzinfo=timezone.utc)
            inclusive = True
    rows = []
    if end and start and start <= end:
        rows = fetch_all(f"""
            SELECT r.reading_id::text AS reading_id, r.sensor_id, r.recorded_at, r.value,
                   coalesce(nullif(trim(r.unit), ''), nullif(trim(s.unit), '')) AS unit,
                   r.quality_status, r.timeframe, r.anomaly_tagging
            {SCOPE}
            JOIN sensor_reading r ON r.sensor_id=s.sensor_id
            WHERE l.company_id = %(cid)s AND s.sensor_id = ANY(%(ids)s) AND {VALID}
              AND r.recorded_at {'>=' if inclusive else '>'} %(start)s AND r.recorded_at <= %(end)s
            ORDER BY r.recorded_at, r.sensor_id, r.reading_id LIMIT %(limit)s
        """, {**params, "start": start, "end": end, "limit": MAX_ROWS + 1})
        if len(rows) > MAX_ROWS:
            raise HTTPException(413, f"More than {MAX_ROWS:,} readings. Choose a shorter range or fewer sensors.")
        for row in rows:
            row["recorded_at"] = row["recorded_at"].astimezone(timezone.utc).isoformat(timespec="microseconds")
    return dict(sensors=sensors, start=start, end=end, readings=rows, statistics=series_statistics(rows))


@router.get("/history")
def monitoring_history(
    cid: Company,
    sensor_id: Annotated[list[SensorId], Query(min_length=1, max_length=8)],
    start: AwareDatetime | None = None,
    end: AwareDatetime | None = None,
    hours: int = Query(168, ge=1, le=1440),
):
    """Shared replay window. Repeat sensor_id for each sensor. Timestamps require a time zone."""
    return history(cid, sensor_id, start, end, hours)


@router.get("/readings")
def monitoring_readings(
    cid: Company, sensor_id: SensorId, hours: int = Query(168, ge=1, le=1440),
    start: AwareDatetime | None = None, end: AwareDatetime | None = None,
):
    result = history(cid, [sensor_id], start, end, hours)
    sensor = result.pop("sensors")[0]
    return dict(sensor=sensor, latest_recorded_at=sensor["latest_recorded_at"], **result)
