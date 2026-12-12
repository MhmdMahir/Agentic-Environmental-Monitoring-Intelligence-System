> **Legacy instructions for the earlier branch.** On `mahir-dashboard-generalized`, use [dashboard setup](SETUP_DASHBOARD.md) and the [monitoring API guide](Dashboard%20guide%20documentation.md). Only migration 001 belongs in a new dashboard database.

# Angstrom Environmental Dashboard — Beginner Implementation Guide

**Repository:** [armstrong-environment-monitor — `mahir` branch](https://github.com/MhmdMahir/armstrong-environment-monitor/tree/mahir)  
**Purpose:** Explain **how we built the environmental dashboard**, starting from the OpenAQ CSV and ending with charts displaying PostgreSQL readings in React.  
**Audience:** A beginner developer joining this project.  
**Local environment used:** Windows, Docker Desktop, Python virtual environment, FastAPI on port **8001**, React/Vite on port **5173**.

> This is a dashboard implementation walkthrough, **not** a general guide to all project features. It assumes the existing project and Casdoor login are already available. No live OpenAQ polling is required for the historical dashboard; refreshing the page or API only retrieves data already stored in PostgreSQL.

## 1. The dashboard data flow

```text
OpenAQ API
   │  Python download scripts
   ▼
backend/dataset/data/openaq_multi_sensor.csv
   │  import_to_postgres.py
   ▼
PostgreSQL database: armstrong
   │  company → location → device → sensor → sensor_reading
   ▼
FastAPI: /monitoring/*
   │  authenticated JSON responses
   ▼
React monitoringService.ts
   │
   ▼
MonitoringDashboard.tsx / MonitoringHistory.tsx / SensorTrendChart.tsx
   │
   ▼
Browser: http://localhost:5173/dashboard
```

**Key concept:** React does **not** read the CSV and does **not** connect directly to PostgreSQL. Only the Python importer loads CSV data. The browser requests readings from FastAPI, which queries PostgreSQL.

## 2. Files used for the dashboard

| File in `mahir` | What it does |
|---|---|
| `backend/dataset/script/explore_openAQ.py` | Discovers OpenAQ locations and sensor identifiers |
| `backend/dataset/data/openaq_kl_stations.csv` | Station metadata; **not** measurement history |
| `backend/dataset/script/download_multi_sensor.py` | Downloads time-series readings for multiple sensor types |
| `backend/dataset/data/openaq_multi_sensor.csv` | Combined measurements used for database import |
| `backend/migrations/001_init.sql` | Creates the original relational tables |
| `backend/migrations/002_company_casdoor_org.sql` | Links companies to Casdoor organizations |
| `backend/migrations/003_openaq_integration.sql` | Adds external OpenAQ identifiers and unique indexes |
| `backend/dataset/script/import_to_postgres.py` | Validates CSV and inserts locations, devices, sensors and readings |
| `backend/src/monitoring/router.py` | The dashboard API endpoints |
| `backend/src/main.py` | Registers the monitoring router |
| `frontend/vite.config.ts` | Proxies `/monitoring` requests to FastAPI |
| `frontend/src/features/monitoring/services/monitoringService.ts` | Fetches monitoring JSON from the API |
| `frontend/src/features/monitoring/components/MonitoringDashboard.tsx` | Displays monitoring metrics, station controls and history |
| `frontend/src/features/monitoring/components/MonitoringHistory.tsx` | Displays historical readings |
| `frontend/src/features/monitoring/components/SensorTrendChart.tsx` | Reusable sensor time-series chart |
| `frontend/src/pages/DashboardPage.tsx` | Places the monitoring component inside the existing dashboard layout |

Use the actual files on the `mahir` branch; do not recreate an older example dashboard over newer team changes.

## 3. Step A — Understand the CSV

Open `backend/dataset/data/openaq_multi_sensor.csv`. Each data row represents **one observation from one sensor at one time**.

| CSV column | Meaning |
|---|---|
| `openaq_location_id` | OpenAQ's external station identifier |
| `station_name` | Station name, e.g. Setapak |
| `latitude`, `longitude` | Station coordinates |
| `sensor_id` | **External** OpenAQ sensor identifier |
| `parameter` | `pm1`, `pm25`, `temperature`, `relativehumidity`, `um003`, etc. |
| `unit` | Measurement unit, e.g. `µg/m³`, `%`, `c` |
| `datetime_utc` | Timestamp in UTC |
| `value` | Actual measurement value |

---


| No. | Parameter | Definition | Purpose / Significance |
| --- | --- | --- | --- |
| 1 | PM₁ (µg/m³) | Particulate Matter with a diameter of 1 micrometre (µm) or smaller. | Measures very fine airborne particles that can penetrate deep into the respiratory system and potentially reach the lungs. |
| 2 | PM₂.₅ (µg/m³) | Particulate Matter with a diameter of 2.5 micrometres (µm) or smaller. | Indicates fine particle pollution, which can enter the lungs and may contribute to respiratory and cardiovascular health problems. |
| 3 | Relative Humidity (%) | The percentage of water vapour present in the air relative to the maximum amount of water vapour the air can hold at a given temperature. | Indicates the moisture level in the surrounding environment and can influence particle formation and sensor readings. |
| 4 | Temperature (°C) | A measurement of the degree of hotness or coldness of the surrounding air. | Provides information about environmental conditions and can affect humidity, air quality, and sensor performance. |
| 5 | Particles ≥ 0.3 µm (particles/cm³) | The number concentration of airborne particles with a diameter equal to or greater than 0.3 micrometres in one cubic centimetre of air. | Indicates the concentration of suspended particles in the environment and helps assess airborne particle levels. |

The project downloaded historical data using `download_multi_sensor.py`. To run that downloader **only if the CSV is missing or needs refreshing**:

```cmd
cd C:\Users\ASUS\armstrong-environment-monitor\backend
.venv\Scripts\activate
python dataset\script\download_multi_sensor.py
```

The downloader needs `OPENAQ_API_KEY` in `backend/.env`. Don't commit the API key. A newly downloaded dataset is not automatically in the database; rerun the importer when new data is available.

## 4. Step B — Prepare the database schema

The original database supports the relationship:

```text
company (company_id)
  └── location (location_id, company_id)
        └── device (device_id, location_id)
              └── sensor (sensor_id, device_id)
                    └── sensor_reading (reading_id, sensor_id)
```

Migration `003_openaq_integration.sql` extends, rather than replaces, that schema:

- `location.external_source` and `location.external_location_id` identify an OpenAQ station.
- `device.data_source` marks an external monitoring device.
- `sensor.external_sensor_id` stores OpenAQ's sensor ID independently of PostgreSQL's `sensor_id`.
- Unique indexes help avoid duplicate external locations, sensors and hourly readings.

**For a new, empty local development database only**, create `armstrong` and apply migrations **in order** from the repository root. Do not run `001_init.sql` against a populated database.

```cmd
docker compose up -d database
docker compose exec database createdb -U admin armstrong
```

If PostgreSQL says `armstrong` already exists, **skip the `createdb` command**. Check which migrations have already been applied before running any SQL again.

On Windows CMD, apply the migrations by piping the file to PostgreSQL:

```cmd
docker compose exec -T database psql -X -v ON_ERROR_STOP=1 -U admin -d armstrong < backend\migrations\001_init.sql
docker compose exec -T database psql -X -v ON_ERROR_STOP=1 -U admin -d armstrong < backend\migrations\002_company_casdoor_org.sql
docker compose exec -T database psql -X -v ON_ERROR_STOP=1 -U admin -d armstrong < backend\migrations\003_openaq_integration.sql
```

For an **existing** project database, apply **only the pending migration**. Back up the database first. The SQL migration files are not automatically executed by Docker Compose.

## 5. Step C — Set up the correct company before import

The importer uses `OPENAQ_IMPORT_COMPANY_ID` from `backend/.env`, and the API only shows readings belonging to the logged-in user's company.

To inspect companies:

```cmd
docker compose exec database psql -U admin -d armstrong -c "SELECT company_id, company_name, casdoor_org FROM company;"
```

In the development database we investigated, the records were:

| Company ID | `casdoor_org` | What happened |
|---:|---|---|
| 1 | `built-in` | First import mistakenly associated OpenAQ data here |
| 2 | `armstrong-environment-monitor` | Organization used by the application login |

The API initially returned `{"locations":0,"devices":0,"sensors":0,"readings":0}` because the data was owned by company 1 while the logged-in user belonged to company 2. We corrected the **five OpenAQ locations** to company 2, preserving all their child devices, sensors and readings.

**Do not blindly move company ownership on a new installation.** Identify the correct organization **before** import. For the development organization used here, set:

```dotenv
# backend/.env — use the actual ID from your local company table
OPENAQ_IMPORT_COMPANY_ID=2
```

Also configure the actual database URL in `backend/.env` (do not commit the password):

```dotenv
DATABASE_URL=postgresql://admin:YOUR_LOCAL_PASSWORD@localhost:5432/armstrong
```

The chosen company must exist before importing. Existing Casdoor setup and other credentials are documented in the repository's `docs/SETUP.md`.

## 6. Step D — Import the CSV into PostgreSQL

Start the database and activate the backend virtual environment, then run the existing importer:

```cmd
cd C:\Users\ASUS\armstrong-environment-monitor
docker compose up -d database
cd backend
.venv\Scripts\activate
pip install -r requirements.txt
python dataset\script\import_to_postgres.py
```

The importer should report locations, sensors, unique CSV rows and newly inserted readings. It:

1. Validates station IDs, sensor IDs, coordinates, timestamps and numeric measurements.
2. Creates or reuses each external `location` under the selected `company_id`.
3. Creates or reuses an OpenAQ `device` for the station.
4. Creates or reuses each `sensor`, mapping external OpenAQ ID to the generated internal PostgreSQL ID.
5. Inserts hourly observations into `sensor_reading`, skipping matching duplicates.

**Important:** A successful import does not imply all sensors report live. The imported readings are labelled `unverified`; use the true measurement timestamps for freshness.

### Verify the imported data

Enter PostgreSQL:

```cmd
docker compose exec database psql -U admin -d armstrong
```

Then query the imported data:

```sql
SELECT
    c.company_id,
    c.casdoor_org,
    COUNT(DISTINCT l.location_id) AS locations,
    COUNT(DISTINCT d.device_id) AS devices,
    COUNT(DISTINCT s.sensor_id) AS sensors,
    COUNT(DISTINCT r.reading_id) AS readings
FROM company c
LEFT JOIN location l ON l.company_id = c.company_id
    AND l.external_source = 'openaq'
LEFT JOIN device d ON d.location_id = l.location_id
LEFT JOIN sensor s ON s.device_id = d.device_id
LEFT JOIN sensor_reading r ON r.sensor_id = s.sensor_id
GROUP BY c.company_id, c.casdoor_org
ORDER BY c.company_id;
```

**Our verified development result:** company 2 had **5 locations, 5 devices, 25 sensors, and 29,157 readings**. These counts are an example checkpoint, **not numbers every new developer will necessarily obtain**.

To see sensor types:

```sql
SELECT s.sensor_type, COUNT(DISTINCT s.sensor_id) AS sensor_count,
       COUNT(r.reading_id) AS reading_count
FROM sensor s
JOIN device d ON d.device_id = s.device_id
JOIN location l ON l.location_id = d.location_id
LEFT JOIN sensor_reading r ON r.sensor_id = s.sensor_id
WHERE l.external_source = 'openaq'
GROUP BY s.sensor_type
ORDER BY s.sensor_type;
```

Exit `psql` with `\q`.

## 7. Step E — Expose the data through FastAPI

The endpoint code already exists in `backend/src/monitoring/router.py` and is registered in `backend/src/main.py`.

| Request (through Vite) | Purpose |
|---|---|
| `GET /monitoring/summary` | Count company-scoped locations, devices, sensors, readings |
| `GET /monitoring/locations` | Fetch monitoring stations, coordinates and latest reading |
| `GET /monitoring/sensors?location_id=4` | Get sensors in one station; `4` was Setapak in our local DB |
| `GET /monitoring/readings?sensor_id=11&hours=168` | Get one sensor's stored hourly history; `11` was a PM1 sensor in our local DB |

**Always obtain actual internal IDs from your own API.** Do not assume a fresh installation uses `location_id=4` or `sensor_id=11`.

The monitoring endpoints reuse `company_id` from the inventory router. At present, that dependency also requires **Casdoor organization-admin access**, preventing another company's readings from being returned.

Start FastAPI from `backend` (the port used in this project workflow is **8001**):

```cmd
python -m uvicorn src.main:app --host 127.0.0.1 --port 8001 --reload
```

Swagger documentation is at <http://localhost:8001/docs>. The OpenAQ endpoints are protected; opening them outside your authenticated frontend session may return 401.

## 8. Step F — Connect React to FastAPI

In `frontend/vite.config.ts`, the Vite development proxy points to FastAPI on port **8001**. Ensure that `/monitoring` is included alongside `/auth`, `/admin`, `/chat` and `/inventory`:

```ts
server: {
  proxy: {
    '/auth': 'http://localhost:8001',
    '/admin': 'http://localhost:8001',
    '/chat': 'http://localhost:8001',
    '/inventory': 'http://localhost:8001',
    '/monitoring': 'http://localhost:8001',
  },
},
```

The browser uses `http://localhost:5173`; Vite forwards these requests to FastAPI. This also allows the browser's login cookie to be used through the same frontend hostname.

The React `monitoringService.ts` wraps `fetch('/monitoring/...')` calls. The component requests the company summary, station list, sensors at the selected station, and hourly readings. `MonitoringDashboard.tsx` is rendered from the existing `DashboardPage.tsx` routing logic; the chart components use **Recharts**, already installed in the frontend.

### How the UI displays several sensors

- Select a location (for example, Setapak).
- Request its sensors with `/monitoring/sensors?location_id=...`.
- Identify PM1, PM2.5, temperature and relative-humidity sensor IDs by `sensor_type`.
- Request each sensor's readings via `/monitoring/readings?sensor_id=...`.
- Render the separate time-series with correct units and labels. **Do not plot `%` humidity and `°C` temperature against an unlabelled shared axis.**
- For station comparisons, request the **same parameter** across different stations and align observations using timestamps, not array positions.

### What freshness means

`latest_recorded_at` is the timestamp of the newest stored measurement. It is **not** the time the React page was refreshed. An external station can be marked **recent** (up to 2 hours), **delayed** (2–24 hours), **stale** (over 24 hours), or **unknown** (no timestamp) using project-defined thresholds. That is a **data freshness indicator**, not proof that a physical device is online or offline.

**Limitation of current API:** `/monitoring/readings` anchors the requested period to *each sensor's latest observation*. Different stations might therefore represent different calendar windows. For scientific comparisons, the next backend improvement is a common `start`/`end` range across all sensors.

## 9. Step G — Run the complete dashboard locally

Use separate terminals; leave each running.

**Terminal 1 — project root:**

```cmd
docker compose up -d
```

**Terminal 2 — backend directory:**

```cmd
cd C:\Users\ASUS\armstrong-environment-monitor\backend
.venv\Scripts\activate
python -m uvicorn src.main:app --host 127.0.0.1 --port 8001 --reload
```

**Terminal 3 — frontend directory:**

```cmd
cd C:\Users\ASUS\armstrong-environment-monitor\frontend
npm install
npm run dev
```

Go to **<http://localhost:5173>**, sign in through Casdoor, then open **<http://localhost:5173/dashboard>**.

### Verify in this order

| Test | Expected result |
|---|---|
| `http://localhost:5173/auth/me` | Authenticated user JSON; company organization is correct |
| `http://localhost:5173/monitoring/summary` | Nonzero monitoring counts after import |
| `http://localhost:5173/monitoring/locations` | Array of imported stations |
| `/monitoring/sensors?location_id=<actual ID>` | Multiple available sensor types |
| `/monitoring/readings?sensor_id=<actual ID>&hours=168` | Timestamped numeric readings |
| Dashboard station selector | Shows selected station data |
| Sensor charts | Show real history with the right unit |
| Freshness indicator | Reflects timestamp age, not page refresh |

Check the frontend build:

```cmd
cd C:\Users\ASUS\armstrong-environment-monitor\frontend
npm run build
```

## 10. Troubleshooting we actually encountered

| Symptom | Likely explanation / next check |
|---|---|
| `FileNotFoundError` for `backend\\dataset\\data\\...` | Script was already running from `backend`, causing an extra `backend` in the path. Use `Path(__file__).resolve()`-based paths. |
| `GET /auth/me` returns `401` before login | Normal for an unauthenticated browser. Log in using the frontend. |
| OAuth `/auth/callback` returns `400` | Inspect the **response body**. In repository code, it can be `Invalid state` or a failed authorization-code exchange. Check `REDIRECT_URI=http://localhost:5173/auth/callback`, registered Casdoor callback URL, cookie host, and avoid reusing old callback links. |
| Login fails after backend restart | Sessions are stored in a Python in-memory dictionary; restarting loses them. Sign in again. |
| Monitoring API returns `403` | Current monitoring dependency requires Casdoor organization-admin permission. |
| Monitoring API returns `422` | Supply required query parameters (`location_id` or `sensor_id`). |
| Monitoring API returns four zeros | Check company ownership using SQL: imported data may belong to a different `company_id` than the logged-in Casdoor organization. |
| Vite API requests return `404` / wrong response | Confirm `/monitoring` proxy and matching backend port **8001**; restart Vite after config edits. |
| Chart loads but shows old dates | The CSV is historical. Frontend polling **does not** ingest new OpenAQ data. Re-download and reimport, or build scheduled ingestion later. |
| Reimport creates duplicates or conflicts | Inspect existing `company_id`, source IDs and unique indexes. The importer is intended to skip matching hourly readings. Do not delete tables to resolve a conflict. |

### Important company ownership lesson

Our initial CSV import was associated with Casdoor's `built-in` company (ID 1), while the logged-in user was in `armstrong-environment-monitor` (ID 2). Consequently the secure monitoring API returned zeros. On that development database only, five OpenAQ `location` rows were transferred to company 2, preserving the connected devices, sensors and readings. A new developer should **set the correct import company first**, not copy the previous database transfer blindly.

## 11. Database backup for dashboard development

Before changing migrations or large imports, save a PostgreSQL backup **outside Git**:

```cmd
REM From the repository root — writes a backup inside the container
docker compose exec database pg_dump -U admin -d armstrong -f /tmp/armstrong_backup.sql

REM Copy to Windows using the container name from docker-compose.yml
mkdir backups
```

Copy the file to Windows using this Windows CMD command:

```cmd
for /f %i in ('docker compose ps -q database') do docker cp %i:/tmp/armstrong_backup.sql .\backups\armstrong_backup.sql
```

Avoid putting SQL dumps or secrets in a public repository; the current `mahir` branch includes a `backups/` directory, so check its contents and repository access policy before pushing more dumps.

## 12. What is complete and what comes next

**Completed in our development workflow:**

- Created and downloaded an OpenAQ multi-sensor CSV.
- Extended the relational schema with migration `003`.
- Imported the CSV into PostgreSQL with source-aware ID mapping.
- Verified **5 stations, 5 devices, 25 sensors and 29,157 readings** for the correctly authenticated company.
- Created authenticated monitoring API endpoints.
- Connected the React frontend to those endpoints for environmental measurements and history.

**Next improvements (not prerequisites for this historical dashboard):** shared calendar date windows for fair comparisons, fewer API requests through batch endpoints, actual scheduled OpenAQ ingestion, better data-quality validation, and sensor/device connectivity handling for physical IoT hardware. OpenAQ outdoor observations should not be presented as measurements taken inside a company facility.

---

**Quick recap:** `CSV → importer → PostgreSQL relationships → authenticated FastAPI `/monitoring` routes → React service → Recharts dashboard`. The CSV is imported once (or again for new readings); the frontend always reads through the API.

---
Happy coding
