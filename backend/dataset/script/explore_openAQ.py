
import os
import csv
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("OPENAQ_API_KEY")

if not API_KEY:
    raise RuntimeError("Set OPENAQ_API_KEY in backend/.env")

BASE_URL = "https://api.openaq.org/v3"
HEADERS = {"X-API-Key": API_KEY}
OUTPUT_FILE =r"backend\dataset\data\openaq_kl_stations.csv"

def get_locations():
    all_locations = []
    page = 1

    while True:
        response = requests.get(
            f"{BASE_URL}/locations",
            headers=HEADERS,
            params={
                "coordinates": "3.1390,101.6869",
                "radius": 25000,
                "limit": 100,
                "page": page,
            },
            timeout=30,
        )
        response.raise_for_status()

        payload = response.json()
        results = payload.get("results", [])
        all_locations.extend(results)

        if len(results) < 100:
            break

        page += 1

    return all_locations


locations = get_locations()

with open(
    OUTPUT_FILE,
    "w",
    newline="",
    encoding="utf-8",
) as file:
    writer = csv.writer(file)
    writer.writerow([
        "openaq_location_id",
        "station_name",
        "latitude",
        "longitude",
        "sensor_id",
        "parameter",
        "unit",
        "last_updated",
    ])

    for loc in locations:
        coordinates = loc.get("coordinates") or {}

        for sensor in loc.get("sensors", []):
            parameter = sensor.get("parameter") or {}

            writer.writerow([
                loc["id"],
                loc.get("name"),
                coordinates.get("latitude"),
                coordinates.get("longitude"),
                sensor.get("id"),
                parameter.get("name"),
                parameter.get("units"),
                loc.get("datetimeLast"),
            ])

print(f"Found {len(locations)} locations")
print("Saved openaq_kl_stations.csv")
