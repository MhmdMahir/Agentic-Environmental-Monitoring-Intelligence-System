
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

            if value < 0:
                raise ValueError(
                    "Negative environmental reading"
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

with psycopg.connect(DATABASE_URL) as conn:

    with conn.cursor() as cur:

        # Confirm company exists
        cur.execute(
            "SELECT company_id FROM company "
            "WHERE company_id = %s",
            (COMPANY_ID,)
        )

        if cur.fetchone() is None:
            raise RuntimeError(
                f"Company {COMPANY_ID} not found"
            )

        # Count existing OpenAQ readings
        cur.execute("""
            SELECT COUNT(*)
            FROM sensor_reading r
            JOIN sensor s
              ON s.sensor_id = r.sensor_id
            JOIN device d
              ON d.device_id = s.device_id
            JOIN location l
              ON l.location_id = d.location_id
            WHERE l.company_id = %s
              AND l.external_source = 'openaq'
              AND r.timeframe = 'hourly'
        """, (COMPANY_ID,))

        count_before = cur.fetchone()[0]

        # =================================
        # 3. IMPORT LOCATIONS AND DEVICES
        # =================================

        location_map = {}
        device_map = {}

        for external_id, info in locations.items():
            name, latitude, longitude = info

            cur.execute("""
                INSERT INTO location (
                    company_id,
                    location_name,
                    latitude,
                    longitude,
                    external_source,
                    external_location_id
                )
                VALUES (%s, %s, %s, %s, 'openaq', %s)
                ON CONFLICT (
                    company_id,
                    external_source,
                    external_location_id
                )
                WHERE external_source IS NOT NULL
                  AND external_location_id IS NOT NULL
                DO NOTHING
                RETURNING location_id
            """, (
                COMPANY_ID,
                name,
                latitude,
                longitude,
                external_id,
            ))

            created = cur.fetchone()

            if created:
                db_location_id = created[0]
            else:
                cur.execute("""
                    SELECT location_id
                    FROM location
                    WHERE company_id = %s
                      AND external_source = 'openaq'
                      AND external_location_id = %s
                """, (COMPANY_ID, external_id))

                db_location_id = cur.fetchone()[0]

            location_map[external_id] = db_location_id

            serial = (
                f"openaq:{COMPANY_ID}:{external_id}"
            )

            cur.execute("""
                INSERT INTO device (
                    location_id,
                    device_name,
                    serial_no,
                    device_type,
                    data_source
                )
                VALUES (
                    %s, %s, %s,
                    'external_station', 'openaq'
                )
                ON CONFLICT (serial_no)
                DO NOTHING
                RETURNING device_id
            """, (
                db_location_id,
                f"OpenAQ - {name}",
                serial,
            ))

            created = cur.fetchone()

            if created:
                db_device_id = created[0]
            else:
                cur.execute("""
                    SELECT
                        device_id,
                        location_id,
                        data_source
                    FROM device
                    WHERE serial_no = %s
                """, (serial,))

                existing = cur.fetchone()

                if (
                    existing is None
                    or existing[1] != db_location_id
                    or existing[2] != "openaq"
                ):
                    raise RuntimeError(
                        "Conflicting device: " + serial
                    )

                db_device_id = existing[0]

            device_map[external_id] = db_device_id

        # =================================
        # 4. IMPORT SENSORS
        # =================================

        sensor_map = {}

        for external_sensor_id, info in sensors.items():
            external_location_id, parameter, unit = info

            device_id = device_map[external_location_id]

            cur.execute("""
                INSERT INTO sensor (
                    device_id,
                    sensor_name,
                    sensor_type,
                    unit,
                    external_sensor_id
                )
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (
                    device_id,
                    external_sensor_id
                )
                WHERE external_sensor_id IS NOT NULL
                DO NOTHING
                RETURNING sensor_id
            """, (
                device_id,
                f"OpenAQ {parameter}",
                parameter,
                unit,
                external_sensor_id,
            ))

            created = cur.fetchone()

            if created:
                db_sensor_id = created[0]
            else:
                cur.execute("""
                    SELECT
                        sensor_id,
                        sensor_type,
                        unit
                    FROM sensor
                    WHERE device_id = %s
                      AND external_sensor_id = %s
                """, (device_id, external_sensor_id))

                existing = cur.fetchone()

                if (
                    existing is None
                    or existing[1] != parameter
                    or existing[2] != unit
                ):
                    raise RuntimeError(
                        "Conflicting sensor: "
                        + external_sensor_id
                    )

                db_sensor_id = existing[0]

            sensor_map[external_sensor_id] = db_sensor_id

        # =================================
        # 5. IMPORT READINGS IN BATCHES
        # =================================

        insert_sql = """
            INSERT INTO sensor_reading (
                sensor_id,
                recorded_at,
                value,
                unit,
                quality_status,
                timeframe
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (
                sensor_id,
                recorded_at
            )
            WHERE timeframe = 'hourly'
            DO NOTHING
        """

        batch = []
        batch_size = 1000

        for key, reading in readings.items():
            external_sensor_id, timestamp = key
            value, unit = reading

            batch.append((
                sensor_map[external_sensor_id],
                timestamp,
                value,
                unit,
                "unverified",
                "hourly",
            ))

            if len(batch) >= batch_size:
                cur.executemany(insert_sql, batch)
                batch.clear()

        if batch:
            cur.executemany(insert_sql, batch)

        # Count OpenAQ readings after import
        cur.execute("""
            SELECT COUNT(*)
            FROM sensor_reading r
            JOIN sensor s
              ON s.sensor_id = r.sensor_id
            JOIN device d
              ON d.device_id = s.device_id
            JOIN location l
              ON l.location_id = d.location_id
            WHERE l.company_id = %s
              AND l.external_source = 'openaq'
              AND r.timeframe = 'hourly'
        """, (COMPANY_ID,))

        count_after = cur.fetchone()[0]

    # Commit happens automatically on success.
    # Exceptions trigger rollback.


print("\n=== IMPORT COMPLETED ===")
print(f"Company ID: {COMPANY_ID}")
print(f"Locations processed: {len(location_map)}")
print(f"Devices processed: {len(device_map)}")
print(f"Sensors processed: {len(sensor_map)}")
print(f"Unique CSV readings: {len(readings)}")
print(f"New readings inserted: {count_after - count_before}")
print(
    f"Readings already present: "
    f"{len(readings) - (count_after - count_before)}"
)
print(f"Total OpenAQ hourly readings: {count_after}")
