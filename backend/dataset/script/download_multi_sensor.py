
import csv
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parents[2]
DATA_DIR = BACKEND / "dataset" / "data"
OUTPUT = DATA_DIR / "openaq_multi_sensor.csv"

load_dotenv(BACKEND / ".env")

API_KEY = os.getenv("OPENAQ_API_KEY")
if not API_KEY:
    raise RuntimeError("OPENAQ_API_KEY is missing")

BASE_URL = "https://api.openaq.org/v3"

# Begin with five locations
LOCATION_IDS = {
    "6526420",  # Setapak
    "6531214",  # KLCC
    "6488126",  # Mont Kiara
    "3331918",  # Taman Tun Dr. Ismail
    "6551978",  # Damansara Heights
}

PARAMETERS = {
    "pm1",
    "pm25",
    "pm10",
    "temperature",
    "relativehumidity",
    "um003",
}

DAYS = 60
END = datetime.now(timezone.utc)
START = END - timedelta(days=DAYS)

session = requests.Session()
session.headers.update({"X-API-Key": API_KEY})


def request_page(sensor_id, page):
    url = f"{BASE_URL}/sensors/{sensor_id}/hours"

    for attempt in range(5):
        try:
            response = session.get(
                url,
                params={
                    "datetime_from": START.isoformat(),
                    "datetime_to": END.isoformat(),
                    "limit": 1000,
                    "page": page,
                },
                timeout=60,
            )

            if response.status_code in (
                429, 500, 502, 503, 504
            ):
                retry_after = response.headers.get(
                    "Retry-After", ""
                )
                delay = (
                    min(float(retry_after), 120)
                    if retry_after.isdigit()
                    else min(2 ** (attempt + 1), 60)
                )
                time.sleep(delay)
                continue

            response.raise_for_status()
            return response.json()

        except (requests.Timeout,
                requests.ConnectionError):
            if attempt == 4:
                raise
            time.sleep(2 ** (attempt + 1))

    raise RuntimeError(
        f"Unable to fetch sensor {sensor_id}, "
        f"page {page}"
    )


def download_sensor(sensor_id):
    page = 1
    readings = []

    while True:
        payload = request_page(sensor_id, page)
        batch = payload.get("results", [])

        readings.extend(batch)

        if len(batch) < 1000:
            break

        page += 1
        time.sleep(1)

    return readings


def load_sensors():
    path = DATA_DIR / "openaq_kl_stations.csv"

    with path.open(
        newline="", encoding="utf-8-sig"
    ) as file:
        rows = list(csv.DictReader(file))

    sensors = {}

    for row in rows:
        location_id = row["openaq_location_id"]
        parameter = row["parameter"].lower()

        if location_id not in LOCATION_IDS:
            continue

        if parameter not in PARAMETERS:
            continue

        if not row["sensor_id"].strip().isdigit():
            continue

        sensors[row["sensor_id"]] = row

    return list(sensors.values())


def main():
    sensors = load_sensors()
    print(f"Selected {len(sensors)} sensors")

    columns = [
        "openaq_location_id",
        "station_name",
        "latitude",
        "longitude",
        "sensor_id",
        "parameter",
        "unit",
        "datetime_utc",
        "value",
    ]

    total = 0
    sensor_counts = {}
    seen = set()
    failures = []

    with OUTPUT.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=columns
        )
        writer.writeheader()

        for sensor in sensors:
            sensor_id = sensor["sensor_id"]
            parameter = sensor["parameter"]

            print(
                f"\nDownloading {sensor['station_name']} "
                f"- {parameter} ({sensor_id})"
            )

            try:
                readings = download_sensor(sensor_id)
            except (requests.RequestException,
                    RuntimeError) as exc:
                failures.append((sensor_id, str(exc)))
                print(f"ERROR: {exc}")
                continue

            count = 0

            for reading in readings:
                period = reading.get("period") or {}
                timestamp = (
                    (period.get("datetimeTo") or {})
                    .get("utc")
                )

                value = reading.get("value")

                if timestamp is None or value is None:
                    continue

                key = (sensor_id, timestamp)

                if key in seen:
                    continue

                seen.add(key)

                writer.writerow({
                    "openaq_location_id": sensor[
                        "openaq_location_id"
                    ],
                    "station_name": sensor[
                        "station_name"
                    ],
                    "latitude": sensor["latitude"],
                    "longitude": sensor["longitude"],
                    "sensor_id": sensor_id,
                    "parameter": parameter,
                    "unit": sensor["unit"],
                    "datetime_utc": timestamp,
                    "value": value,
                })

                count += 1

            sensor_counts[sensor_id] = count
            total += count

            print(f"Saved {count} readings")
            time.sleep(1)

    print("\n=== DOWNLOAD SUMMARY ===")
    print(f"Total readings: {total}")
    print(f"Sensors with data: {sum(
        count > 0 for count in sensor_counts.values()
    )}")
    print(f"Sensors >= 1000 rows: {sum(
        count >= 1000 for count in sensor_counts.values()
    )}")
    print(f"Failed sensors: {len(failures)}")
    print(f"Saved to: {OUTPUT}")

    if failures:
        print("Failed sensor IDs:")
        for sensor_id, error in failures:
            print(sensor_id, error)


if __name__ == "__main__":
    main()
