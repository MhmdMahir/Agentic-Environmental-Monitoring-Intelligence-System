
import csv
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parents[2]
OUTPUT = BACKEND / "dataset" / "data" / "historical"
OUTPUT.mkdir(parents=True, exist_ok=True)

load_dotenv(BACKEND / ".env")
API_KEY = os.getenv("OPENAQ_API_KEY")

if not API_KEY:
    raise RuntimeError("Missing OPENAQ_API_KEY")

BASE_URL = "https://api.openaq.org/v3"

SENSORS = {
    "setapak": 17523785,
    "klcc": 17558116,
    "mont_kiara": 17241860,
    "ttdi": 11760952,
    "damansara_heights": 17769306,
}

end = datetime.now(timezone.utc)
start = end - timedelta(days=30)

session = requests.Session()
session.headers.update({"X-API-Key": API_KEY})


def fetch_hours(sensor_id):
    page = 1
    readings = []

    while True:
        response = session.get(
            f"{BASE_URL}/sensors/{sensor_id}/hours",
            params={
                "datetime_from": start.isoformat(),
                "datetime_to": end.isoformat(),
                "limit": 1000,
                "page": page,
            },
            timeout=60,
        )

        if response.status_code == 429:
            raise RuntimeError(
                "OpenAQ rate limit reached. "
                "Retry later."
            )

        response.raise_for_status()
        payload = response.json()
        results = payload.get("results", [])
        readings.extend(results)

        print(
            f"Sensor {sensor_id}, page {page}: "
            f"{len(results)} readings"
        )

        if len(results) < 1000:
            break

        page += 1
        time.sleep(0.3)

    return readings


def save_csv(name, sensor_id, readings):
    path = OUTPUT / f"{name}_pm25.csv"

    with path.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.writer(file)

        writer.writerow([
            "sensor_id",
            "parameter",
            "datetime_utc",
            "value",
            "unit",
        ])

        for reading in readings:
            period = reading.get("period") or {}
            timestamp = (
                (period.get("datetimeTo") or {}).get("utc")
                or (period.get("datetimeFrom") or {}).get("utc")
            )

            writer.writerow([
                sensor_id,
                "pm25",
                timestamp,
                reading.get("value"),
                "µg/m³",
            ])

    print(f"Saved {len(readings)} rows to {path}")


for name, sensor_id in SENSORS.items():
    try:
        readings = fetch_hours(sensor_id)
        save_csv(name, sensor_id, readings)
    except requests.RequestException as exc:
        print(f"Failed {name}: {exc}")
    except RuntimeError as exc:
        print(exc)
        break

print("Download process finished.")
