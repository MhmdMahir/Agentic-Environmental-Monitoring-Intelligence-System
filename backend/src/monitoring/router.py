
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query

from src.db import get_pool
from src.inventory.router import company_id


router = APIRouter(
    prefix="/monitoring",
    tags=["monitoring"],
)


def fetch_all(sql: str, params: dict):
    with get_pool().connection() as conn:
        return conn.execute(sql, params).fetchall()


# ==========================================
# 1. DASHBOARD SUMMARY
# ==========================================

@router.get("/summary")
def monitoring_summary(
    cid: int = Depends(company_id),
):
    result = fetch_all("""
        SELECT
            (SELECT COUNT(*)
             FROM location
             WHERE company_id = %(cid)s
               AND external_source = 'openaq'
            ) AS locations,

            (SELECT COUNT(*)
             FROM device d
             JOIN location l
               ON d.location_id = l.location_id
             WHERE l.company_id = %(cid)s
               AND l.external_source = 'openaq'
            ) AS devices,

            (SELECT COUNT(*)
             FROM sensor s
             JOIN device d
               ON s.device_id = d.device_id
             JOIN location l
               ON d.location_id = l.location_id
             WHERE l.company_id = %(cid)s
               AND l.external_source = 'openaq'
            ) AS sensors,

            (SELECT COUNT(*)
             FROM sensor_reading r
             JOIN sensor s
               ON r.sensor_id = s.sensor_id
             JOIN device d
               ON s.device_id = d.device_id
             JOIN location l
               ON d.location_id = l.location_id
             WHERE l.company_id = %(cid)s
               AND l.external_source = 'openaq'
            ) AS readings
    """, {"cid": cid})

    return result[0]


# ==========================================
# 2. MONITORING LOCATIONS
# ==========================================

@router.get("/locations")
def monitoring_locations(
    cid: int = Depends(company_id),
):
    return fetch_all("""
        SELECT
            l.location_id,
            l.location_name,
            l.latitude,
            l.longitude,
            l.external_location_id,
            COUNT(DISTINCT s.sensor_id)
                AS sensor_count,
            MAX(r.recorded_at)
                AS latest_reading
        FROM location l
        LEFT JOIN device d
          ON d.location_id = l.location_id
        LEFT JOIN sensor s
          ON s.device_id = d.device_id
        LEFT JOIN sensor_reading r
          ON r.sensor_id = s.sensor_id
        WHERE l.company_id = %(cid)s
          AND l.external_source = 'openaq'
        GROUP BY l.location_id
        ORDER BY l.location_name
    """, {"cid": cid})


# ==========================================
# 3. SENSORS BY LOCATION
# ==========================================

@router.get("/sensors")
def monitoring_sensors(
    location_id: int,
    cid: int = Depends(company_id),
):
    return fetch_all("""
        SELECT
            s.sensor_id,
            s.sensor_name,
            s.sensor_type,
            s.unit,
            s.external_sensor_id,
            COUNT(r.reading_id)
                AS reading_count,
            MAX(r.recorded_at)
                AS latest_reading
        FROM sensor s
        JOIN device d
          ON s.device_id = d.device_id
        JOIN location l
          ON d.location_id = l.location_id
        LEFT JOIN sensor_reading r
          ON r.sensor_id = s.sensor_id
        WHERE l.company_id = %(cid)s
          AND l.external_source = 'openaq'
          AND l.location_id = %(location_id)s
        GROUP BY s.sensor_id
        ORDER BY s.sensor_type
    """, {
        "cid": cid,
        "location_id": location_id,
    })


# ==========================================
# 4. HISTORICAL SENSOR READINGS
# ==========================================

@router.get("/readings")
def monitoring_readings(
    sensor_id: int,
    hours: int = Query(default=168, ge=1, le=1440),
    cid: int = Depends(company_id),
):
    # Verify sensor belongs to this company.
    sensor = fetch_all("""
        SELECT s.sensor_id, s.sensor_type, s.unit
        FROM sensor s
        JOIN device d
          ON s.device_id = d.device_id
        JOIN location l
          ON d.location_id = l.location_id
        WHERE s.sensor_id = %(sensor_id)s
          AND l.company_id = %(cid)s
          AND l.external_source = 'openaq'
    """, {
        "sensor_id": sensor_id,
        "cid": cid,
    })

    if not sensor:
        raise HTTPException(
            status_code=404,
            detail="Sensor not found",
        )

    # Anchor the historical window to the
    # last stored reading, not the current time.
    # This allows a 30-day chart even if the
    # source stopped reporting.
    latest = fetch_all("""
        SELECT MAX(r.recorded_at) AS latest
        FROM sensor_reading r
        WHERE r.sensor_id = %(sensor_id)s
          AND r.timeframe = 'hourly'
    """, {"sensor_id": sensor_id})[0]["latest"]

    if latest is None:
        return {
            "sensor": sensor[0],
            "latest_recorded_at": None,
            "readings": [],
        }

    start = latest - timedelta(hours=hours)

    readings = fetch_all("""
        SELECT
            recorded_at,
            value,
            unit,
            quality_status
        FROM sensor_reading
        WHERE sensor_id = %(sensor_id)s
          AND timeframe = 'hourly'
          AND recorded_at > %(start)s
          AND recorded_at <= %(latest)s
        ORDER BY recorded_at
        LIMIT 2000
    """, {
        "sensor_id": sensor_id,
        "start": start,
        "latest": latest,
    })

    return {
        "sensor": sensor[0],
        "latest_recorded_at": latest,
        "readings": readings,
    }
