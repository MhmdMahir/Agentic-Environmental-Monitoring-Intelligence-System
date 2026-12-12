
import csv
import math
import os
from datetime import datetime
from pathlib import Path

import psycopg
from dotenv import load_dotenv

# =========================================
# CONFIGURATION
# =========================================

BACKEND_DIR = Path(__file__).resolve().parents[2]

CSV_FILE = (
    BACKEND_DIR / "dataset"
    / "data" / "openaq_multi_sensor.csv"
)

load_dotenv(BACKEND_DIR / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")
COMPANY_ID_TEXT = os.getenv("OPENAQ_IMPORT_COMPANY_ID")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing")

if not COMPANY_ID_TEXT:
    raise RuntimeError(
        "OPENAQ_IMPORT_COMPANY_ID is missing"
    )

COMPANY_ID = int(COMPANY_ID_TEXT)

if not CSV_FILE.is_file():
    raise FileNotFoundError(CSV_FILE)


# =========================================
# STEP 1: VALIDATE CSV BEFORE IMPORTING
# =========================================

required_columns = {
    "openaq_location_id",
    "station_name",
    "latitude",
    "longitude",
    "sensor_id",
    "parameter",
    "unit",
    "datetime_utc",
    "value",
}

locations = {}
sensors = {}
readings = {}
duplicate_csv_rows = 0

with CSV_FILE.open(
    "r", newline="", encoding="utf-8-sig"
) as file:

    reader = csv.DictReader(file)

    if not required_columns.issubset(
        set(reader.fieldnames or [])
    ):
        missing = required_columns - set(
            reader.fieldnames or []
        )
        raise ValueError(
            f"Missing CSV columns: {sorted(missing)}"
        )

    for row_number, row in enumerate(reader, start=2):
        try:
            location_id = str(
                int(row["openaq_location_id"])
            )
            sensor_id = str(int(row["sensor_id"]))

            station_name = row["station_name"].strip()
            parameter = row["parameter"].strip().lower()
            unit = row["unit"].strip()

            latitude = float(row["latitude"])
            longitude = float(row["longitude"])
            value = float(row["value"])

            timestamp = datetime.fromisoformat(
                row["datetime_utc"].replace(
                    "Z", "+00:00"
                )
            )

            if not station_name or not parameter:
                raise ValueError("Empty station/parameter")

            if not (
                math.isfinite(latitude)
                and math.isfinite(longitude)
                and math.isfinite(value)
            ):
                raise ValueError("Non-finite number")

            if not (-90 <= latitude <= 90):
                raise ValueError("Invalid latitude")

            if not (-180 <= longitude <= 180):
                raise ValueError("Invalid longitude")

            if timestamp.tzinfo is None:
                raise ValueError(
                    "Timestamp must contain timezone"
                )

            location_info = (
                station_name, latitude, longitude
            )

            if (
                location_id in locations
                and locations[location_id] != location_info
            ):
                raise ValueError(
                    "Conflicting location metadata"
                )

            locations[location_id] = location_info

            sensor_info = (
                location_id, parameter, unit
            )

            if (
                sensor_id in sensors
                and sensors[sensor_id] != sensor_info
            ):
                raise ValueError(
                    "Conflicting sensor metadata"
                )

            sensors[sensor_id] = sensor_info

            key = (sensor_id, timestamp)

            if key in readings:
                if readings[key] != (value, unit):
                    raise ValueError(
                        "Conflicting duplicate reading"
                    )
                duplicate_csv_rows += 1
                continue

            readings[key] = (value, unit)

        except (ValueError, TypeError, KeyError) as exc:
            raise ValueError(
                f"CSV row {row_number}: {exc}"
            ) from exc


print("=== CSV VALIDATION ===")
print(f"Locations: {len(locations)}")
print(f"Sensors: {len(sensors)}")
print(f"Unique readings: {len(readings)}")
print(f"Duplicate CSV rows: {duplicate_csv_rows}")

if not readings:
    raise RuntimeError("No valid readings found")


# =========================================
# STEP 2: IMPORT IN ONE DB TRANSACTION
# =========================================

with psycopg.connect(DATABASE_URL) as conn, conn.cursor() as cur:
    # Serialize this adapter's imports per company. The ERD deliberately allows
    # other producers to store multiple observations at the same instant.
    cur.execute("SELECT company_id FROM company WHERE company_id = %s FOR UPDATE", (COMPANY_ID,))
    if cur.fetchone() is None:
        raise RuntimeError(f"Company {COMPANY_ID} not found")

    devices = {}
    for station, (name, lat, lon) in locations.items():
        serial = f"openaq:{COMPANY_ID}:{station}"
        cur.execute("""
            SELECT d.device_id, l.company_id FROM device d
            JOIN location l USING (location_id) WHERE d.serial_no = %s
        """, (serial,))
        existing = cur.fetchone()
        if existing:
            if existing[1] != COMPANY_ID:
                raise RuntimeError(f"Conflicting device ownership for {serial}")
            devices[station] = existing[0]
            continue
        cur.execute("""
            INSERT INTO location (company_id, location_name, latitude, longitude)
            VALUES (%s, %s, %s, %s) RETURNING location_id
        """, (COMPANY_ID, name, lat, lon))
        location_id = cur.fetchone()[0]
        cur.execute("""
            INSERT INTO device (location_id, device_name, serial_no, device_type)
            VALUES (%s, %s, %s, 'external_station') RETURNING device_id
        """, (location_id, f"OpenAQ - {name}", serial))
        devices[station] = cur.fetchone()[0]

    sensor_map = {}
    for external_id, (station, parameter, unit) in sensors.items():
        device = devices[station]
        name = f"OpenAQ {parameter} #{external_id}"
        cur.execute("""
            SELECT sensor_id, sensor_type, unit FROM sensor
            WHERE device_id = %s AND sensor_name = %s
        """, (device, name))
        matches = cur.fetchall()
        if matches:
            if len(matches) != 1 or matches[0][1:] != (parameter, unit):
                raise RuntimeError(f"Conflicting sensor {name}")
            sensor_map[external_id] = matches[0][0]
        else:
            cur.execute("""
                INSERT INTO sensor (device_id, sensor_name, sensor_type, unit)
                VALUES (%s, %s, %s, %s) RETURNING sensor_id
            """, (device, name, parameter, unit))
            sensor_map[external_id] = cur.fetchone()[0]

    times = [t for _, t in readings]
    cur.execute("""
        SELECT sensor_id, recorded_at, value, unit FROM sensor_reading
        WHERE sensor_id = ANY(%s) AND recorded_at BETWEEN %s AND %s AND timeframe = 'hourly'
    """, (list(sensor_map.values()), min(times), max(times)))
    stored = {(sid, time): (value, unit) for sid, time, value, unit in cur}
    inserted = 0
    with cur.copy("""
        COPY sensor_reading (sensor_id, recorded_at, value, unit, quality_status, timeframe)
        FROM STDIN
    """) as copy:
        for (external_id, time), (value, unit) in readings.items():
            sid = sensor_map[external_id]
            if (sid, time) in stored:
                if stored[sid, time] != (value, unit):
                    raise ValueError(f"Conflicting stored observation for {sid} at {time}")
                continue
            copy.write_row((sid, time, value, unit, "unverified", "hourly"))
            inserted += 1

print(f"Company ID: {COMPANY_ID}")
print(f"New readings inserted: {inserted}")
print(f"Readings already present: {len(readings) - inserted}")
