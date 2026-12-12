
-- 003_openaq_integration.sql
-- Extend monitoring tables without modifying existing
-- primary keys or foreign-key relationships.

BEGIN;

-- ===========================================
-- 1. LOCATION
-- ===========================================

ALTER TABLE location
    ADD COLUMN IF NOT EXISTS
        external_source TEXT,
    ADD COLUMN IF NOT EXISTS
        external_location_id TEXT;

COMMENT ON COLUMN location.external_source IS
    'External provider, e.g. openaq';

COMMENT ON COLUMN location.external_location_id IS
    'Station ID provided by the external source';

-- Prevent duplicate external locations
-- within the same company.
CREATE UNIQUE INDEX IF NOT EXISTS
    uq_location_external
ON location (
    company_id,
    external_source,
    external_location_id
)
WHERE external_source IS NOT NULL
  AND external_location_id IS NOT NULL;


-- ===========================================
-- 2. DEVICE
-- ===========================================

ALTER TABLE device
    ADD COLUMN IF NOT EXISTS
        data_source TEXT;

COMMENT ON COLUMN device.data_source IS
    'Source: openaq, simulated, or physical';


-- ===========================================
-- 3. SENSOR
-- ===========================================

ALTER TABLE sensor
    ADD COLUMN IF NOT EXISTS
        external_sensor_id TEXT;

COMMENT ON COLUMN sensor.external_sensor_id IS
    'Sensor ID provided by the external source';

-- Prevent duplicate external sensors
-- associated with the same device.
CREATE UNIQUE INDEX IF NOT EXISTS
    uq_sensor_external
ON sensor (
    device_id,
    external_sensor_id
)
WHERE external_sensor_id IS NOT NULL;


-- ===========================================
-- 4. SENSOR READING
-- ===========================================

-- Existing reading_id and sensor_id remain
-- unchanged.
-- For OpenAQ hourly readings, prevent duplicates
-- for the same sensor and timestamp.
CREATE UNIQUE INDEX IF NOT EXISTS
    uq_sensor_hourly_reading
ON sensor_reading (
    sensor_id,
    recorded_at
)
WHERE timeframe = 'hourly';


COMMIT;
