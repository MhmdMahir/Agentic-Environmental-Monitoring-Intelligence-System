BEGIN;

-- Star schema over the app tables. Plain views: always fresh, no ETL.
-- ponytail: swap to materialized views / Airflow-loaded tables when queries get slow.
CREATE SCHEMA analytics;

-- Dimension: sensor with its device, location and company flattened in (Type 1, natural key sensor_id).
CREATE VIEW analytics.dim_sensor AS
SELECT s.sensor_id,
       s.sensor_name,
       s.sensor_type,
       s.unit,
       s.status AS sensor_status,
       s.calibration_date,
       d.device_id,
       d.device_name,
       d.device_type,
       d.serial_no,
       d.firmware_version,
       l.location_id,
       l.location_name,
       l.latitude,
       l.longitude,
       c.company_id,
       c.company_name
FROM sensor s
JOIN device d ON d.device_id = s.device_id
JOIN location l ON l.location_id = d.location_id
JOIN company c ON c.company_id = l.company_id;

-- Dimension: one row per day. Hour-level questions use date_trunc('hour', recorded_at).
-- ponytail: fixed start date, move it if older data is ever loaded.
CREATE VIEW analytics.dim_date AS
SELECT d::date AS date,
       EXTRACT(year FROM d)::int AS year,
       EXTRACT(month FROM d)::int AS month,
       EXTRACT(day FROM d)::int AS day,
       EXTRACT(isodow FROM d)::int AS iso_weekday,
       EXTRACT(week FROM d)::int AS iso_week
FROM generate_series('2024-01-01'::date, (current_date + 365), '1 day') AS d;

-- Fact: one row per reading. company_id is denormalised so every query can filter by tenant without a join.
CREATE VIEW analytics.fact_sensor_reading AS
SELECT r.reading_id,
       r.sensor_id,
       ds.company_id,
       r.recorded_at,
       r.recorded_at::date AS date,
       r.value,
       r.quality_status,
       r.anomaly_tagging
FROM sensor_reading r
JOIN analytics.dim_sensor ds ON ds.sensor_id = r.sensor_id;

-- Read-only role for the chatbot / dashboards. Sees only analytics.
-- No password here: set it out of band with ALTER ROLE analytics_reader PASSWORD '...'.
CREATE ROLE analytics_reader LOGIN;
GRANT USAGE ON SCHEMA analytics TO analytics_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO analytics_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA analytics GRANT SELECT ON TABLES TO analytics_reader;

COMMIT;
