# Dashboard guide documentation

[Run the project locally](SETUP_DASHBOARD.md) · [Database schema](../backend/migrations/001_init.sql) · [FastAPI routes](../backend/src/monitoring/router.py) · [React dashboard](../frontend/src/features/monitoring/)

The dashboard answers three questions. Which sensors belong to my company? What did they measure during a chosen interval? How did those measurements change at each recorded timestamp?

## What changed on `mahir-dashboard-generalized`

| Area | Implementation |
|---|---|
| PostgreSQL | The active migration is the supplied initial ERD. The earlier Casdoor and OpenAQ extensions are archived under `backend/legacy/`. Existing databases are untouched. |
| Identity | [Company resolution](../backend/src/company.py) maps the verified Casdoor owner to a database ID using server configuration. Monitoring, inventory and chatbot inventory search use the same mapping. |
| Import | The [OpenAQ adapter](../backend/dataset/script/import_to_postgres.py) loads the bundled CSV in a transaction using the original tables. Other producers can populate the same tables. |
| API | Inventory and reading queries cover all sources and timeframes. The new `/monitoring/history` request loads multiple sensors on one clock and returns per-series statistics. |
| Interface | Location, sensor and comparison options come from the catalog. UTC filters, playback controls, trend charts, daily counts and paired readings use the selected records. The profile menu uses the signed-in user's initial. |

The browser asks FastAPI for measurements. It never reads the CSV or connects directly to PostgreSQL. **Refresh** requests a new snapshot. The application has no built-in collector for live OEM devices.

## How the ERD is used

```text
company.company_id
  └─ location.company_id
       └─ device.location_id → location.location_id
            └─ sensor.device_id → device.device_id
                 └─ sensor_reading.sensor_id → sensor.sensor_id
```

One company can have many locations, each with multiple devices and sensors. The dashboard includes historical readings from inactive inventory too. It makes no inference about whether a device is online. The existing `sensor_reading(sensor_id, recorded_at DESC)` index supports time-window queries.

The schema has no Casdoor organization field, provider ID fields, or unique sensor/time constraint. These choices keep integration details outside the schema.

- Set `COMPANY_BY_ORG={"factory-east":7,"factory-west":12}` in the backend environment, using your actual Casdoor organization names and company IDs. Only trusted administrators should change that mapping. A mapping to the wrong ID grants the wrong data access. Unmapped owners and missing company rows are denied.
- The OpenAQ adapter reserves device serial `openaq:<company_id>:<station_id>` and sensor name `OpenAQ <parameter> #<source_sensor_id>` within that device. Keep those identifiers stable. The adapter locks the company row, checks metadata, skips identical hourly records and rejects conflicting input. The database itself permits simultaneous readings. Coordinate other writers separately.
- LangGraph normally creates its own checkpoint tables. Chat now uses memory unless `CHAT_DATABASE_URL` points to a **separate** database. In-memory chat history ends at restart. For persistent chat, provision a separate database and configure that URL. Leave `DATABASE_URL` for the ERD.
- The viewer does not save personal filter presets. The ERD has a `dashboard` table, but a verified Casdoor login has no automatic mapping to its local `user_id`.

## Authenticate an API request

Run the two servers as described in [setup](SETUP_DASHBOARD.md). Use `http://localhost:5173` as the browser origin. Vite forwards `/auth` and `/monitoring` to FastAPI on port 8001. [Swagger UI](http://localhost:8001/docs) lists query parameters and validation rules.

1. Navigate to `/auth/login`. The server sets an HTTP-only `oauth_state` cookie for five minutes and redirects to Casdoor.
2. Casdoor returns to `/auth/callback`. FastAPI checks state, exchanges the code, sets the HTTP-only `session` cookie and redirects to `/dashboard`. Start over if a code has already been used.
3. Open `/auth/me`. Confirm `isAdmin` is true. The displayed `org` may differ from the internal token owner used for mapping.
4. Send same-origin GET requests. The browser supplies the cookie automatically. Leave secrets, tokens and company IDs out of URLs. `/auth/logout` invalidates the session. Restarting FastAPI also clears sessions.

### Try the full request sequence

After signing in, open the browser developer console on the dashboard. This example discovers internal IDs and loads up to two sensors in the same location. It prints the actual responses without extracting a cookie.

```js
async function get(path) {
  const response = await fetch(path, { credentials: "same-origin" })
  const body = await response.json()
  if (!response.ok) throw Error(response.status + " " + JSON.stringify(body.detail))
  return body
}

async function inspectHistory() {
  console.table(await get("/monitoring/summary"))
  const locations = await get("/monitoring/locations")
  const location = locations.find(item => item.latest_reading)
  if (!location) return console.log("No recorded measurements for this company")
  const catalog = await get("/monitoring/sensors?location_id=" + location.location_id)
  console.table(catalog)
  const selected = catalog.filter(item => item.reading_count > 0).slice(0, 2)
  if (!selected.length) return
  const query = new URLSearchParams({ hours: "24" })
  for (const sensor of selected) query.append("sensor_id", sensor.sensor_id)
  const result = await get("/monitoring/history?" + query)
  console.table(result.statistics)
  console.table(result.readings.slice(0, 5))
  return result
}
await inspectHistory()
```

## Monitoring API reference

All five endpoints are read-only GET requests with JSON responses. Use positive internal PostgreSQL IDs returned by the API. Source CSV IDs and local IDs can differ. Examples below use IDs from a clean import.

### `GET /monitoring/summary`

No parameters. Returns company-wide counts. These totals stay fixed during replay. They include devices and sensors with no observations. Only valid observations count towards `readings`.

```json
{"locations":5,"devices":5,"sensors":25,"readings":29157}
```

### `GET /monitoring/locations`

No parameters. Returns an array ordered by location name and ID. Each item contains `location_id`, `location_name`, nullable `latitude` and `longitude`, `sensor_count` and nullable `latest_reading`. An empty company returns `[]`.

### `GET /monitoring/sensors?location_id=1`

Omit `location_id` for the full company catalog. An unavailable location returns `[]`. Each row includes the sensor, device, location, valid reading count and observed date bounds. Empty sensors have count zero and null bounds. Example item from the array follows.

```json
{
  "sensor_id": 1, "sensor_type": "pm1", "sensor_name": "OpenAQ pm1 #11760977",
  "unit": "µg/m³", "device_id": 1, "device_name": "OpenAQ - Taman Tun Dr. Ismail",
  "location_id": 1, "location_name": "Taman Tun Dr. Ismail", "reading_count": 1439,
  "first_reading": "2026-09-19T15:00:00+00:00", "latest_reading": "2026-11-18T13:00:00+00:00"
}
```

### `GET /monitoring/readings?sensor_id=1&hours=1`

For a single sensor. Returns `sensor`, `latest_recorded_at`, `start`, `end`, `readings` and `statistics`. The latest timestamp describes the full stored series, even when a date filter selects an earlier interval. An existing sensor with no data returns empty arrays and a null latest timestamp.

### `GET /monitoring/history?sensor_id=1&sensor_id=2&hours=24`

Repeat `sensor_id` to load several sensors, including sensors at different locations. The response uses `sensors` instead of `sensor`, with `latest_recorded_at` per sensor. It supplies one common window. Repeated IDs do not duplicate readings. If any ID is inaccessible, the entire request fails.

| Query input | Rules for both history routes |
|---|---|
| `sensor_id` | Required. One integer for `/readings` or 1–8 occurrences for `/history`. Use values from 1 to 2147483647. |
| `hours` | Optional integer from 1 to 1440, default 168. Used only if `start` is absent. The lower bound is exclusive for relative windows. |
| `end` | Optional timestamp with timezone. Defaults to the latest valid reading among all selected sensors. The end is inclusive. |
| `start` | Optional timestamp with timezone, inclusive. If supplied with `end`, it must be earlier or equal. Specify both bounds for a reproducible query. |

Use an ISO timestamp ending in `Z` for UTC. Encode a positive offset's plus sign as `%2B`. This request selects a single instant, including all matching observations.

```text
/monitoring/history?sensor_id=1&start=2026-11-18T13:00:00Z&end=2026-11-18T13:00:00Z
```

Example response for that request, with database-generated IDs from the test import

```json
{
  "sensors": [{
    "sensor_id": 1, "sensor_type": "pm1", "sensor_name": "OpenAQ pm1 #11760977",
    "unit": "µg/m³", "device_id": 1, "device_name": "OpenAQ - Taman Tun Dr. Ismail",
    "location_id": 1, "location_name": "Taman Tun Dr. Ismail",
    "latest_recorded_at": "2026-11-18T13:00:00+00:00"
  }],
  "start": "2026-11-18T13:00:00+00:00",
  "end": "2026-11-18T13:00:00+00:00",
  "readings": [{
    "reading_id": "1439", "sensor_id": 1, "recorded_at": "2026-11-18T13:00:00.000000+00:00",
    "value": 17.5, "unit": "µg/m³", "quality_status": "unverified",
    "timeframe": "hourly", "anomaly_tagging": null
  }],
  "statistics": [{
    "sensor_id": 1, "unit": "µg/m³", "timeframe": "hourly",
    "count": 1, "minimum": 17.5, "maximum": 17.5, "average": 17.5
  }]
}
```

`reading_id` is a string to preserve BIGINT precision in JavaScript. Rows sort by timestamp, sensor ID and numeric reading ID. Times are serialized with microsecond precision for the replay clock. A blank reading unit falls back to the sensor unit. Missing quality, timeframe, unit and anomaly values can be null. Non-finite numbers and dates outside the supported calendar are excluded. Negative readings and zero are valid.

Statistics cover **all records in the response window**, grouped by sensor, effective unit and timeframe. The mean is the arithmetic mean of observations. Irregular intervals receive no extra weighting. Quality tags are reported, with no automatic exclusion of unverified values.

### Errors and recovery

| Status | Meaning and next action |
|---|---|
| 200 with empty arrays | Valid request without observations. Inspect the catalog and window. Missing points are never filled with zero. |
| 401 | Missing or expired session. Sign in again. |
| 403 | The organization admin check or server-side company lookup failed. Check `COMPANY_BY_ORG`. |
| 404 | At least one requested sensor is missing or belongs to another company. Rediscover IDs from `/sensors` under `/monitoring`. |
| 413 | More than 20,000 valid observations would be returned. Narrow the range or request fewer sensors. No partial data is returned. When splitting inclusive windows, deduplicate boundary rows by `reading_id`. |
| 422 | Missing or invalid ID, invalid hours, too many IDs, missing timezone or reversed explicit dates. Read `detail` for the field or message. |

## Reading the charts and replaying history

The interface compares up to two sensors. It starts at the final observation. **Replay** begins at the first distinct recorded instant. **Pause**, **Resume**, previous/next, the slider and the UTC timestamp field share one cursor. A jump between observations selects the next recorded instant, clamped to the available interval. The speed selector advances 0.5 to 8 distinct timestamps per second. A long gap in the source occupies one step. Chart spacing reflects elapsed time.

- Each panel calculates latest, mean, minimum and maximum from records through the cursor. The displayed observation time makes older values visible when the other sensor reports more often. A sensor without a record yet shows an empty state.
- Different units and timeframes get separate panels. The trend connects measured points. The dashed line is the mean. Dense traces use actual bucket extrema and both endpoints to limit drawing work. Statistics use every selected record. Chart positions use browser millisecond precision. The event slider preserves finer timestamp differences.
- Daily bars count observations on represented UTC days once multiple days exist. A partial day may have fewer samples.
- With two distinct single-series sensors, the scatter plot requires at least two exact shared timestamps. Ambiguous duplicate timestamps are excluded from pairing. The plot does not imply causality.
- To see new database rows, use **Refresh**. Changing filters or refreshing loads a new window and resets the cursor.

## Add a different OEM source

1. Resolve the authorized company and location. Create or reuse a device with a stable unique serial number. The existing inventory UI can manage locations, devices and sensors.
2. Register each channel as a sensor with the actual type and name. Supply units where known. Use a consistent unit spelling and timeframe convention within the producer.
3. Have your trusted ingestion job insert observations using parameterized SQL. Validate the device-to-company relationship, timestamp offset and finite numeric value before writing. Choose a source-specific replay protection strategy. Several distinct samples can legitimately share a timestamp.
4. Refresh the catalog and compare your source counts with the response. The API exposes no public measurement-write route.

```sql
INSERT INTO sensor_reading
    (sensor_id, recorded_at, value, unit, quality_status, timeframe, anomaly_tagging)
VALUES (%s, %s, %s, %s, %s, %s, %s);
```

The placeholders above are psycopg parameters. Bind real measurements in the listed order. The generic UI discovers them without editing a list of recognized parameters.

## Validate changes

Use an isolated test database initialized with `001_init.sql`. The integration tests create and remove fixtures. From `backend` with the environment active, run `python -m pytest -q`. From `frontend` on Node 24, run `node --test tests/replay.test.mjs` and `npm run build`.

The schema was checked by loading the supplied SQL and the active migration separately on PostgreSQL 17 and comparing schema-only dumps. The CSV import was repeated to verify duplicate handling. Tests cover company isolation, missing fields, varying sample intervals, duplicate timestamps, mixed units, statistics, range limits and replay. The local browser checks included a Casdoor login, desktop and mobile playback, an irregular test series and an empty sensor.
