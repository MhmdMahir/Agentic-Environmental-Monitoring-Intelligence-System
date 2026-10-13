BEGIN;

CREATE TABLE company (
    company_id    INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_name  TEXT NOT NULL,
    company_email TEXT,
    company_phone TEXT,
    address       TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE role (
    role_id       INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    role_assigned TEXT NOT NULL UNIQUE,
    description   TEXT
);

CREATE TABLE permission (
    permission_id   INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    permission_name TEXT NOT NULL UNIQUE,
    description     TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE role_permission (
    role_id       INT NOT NULL REFERENCES role (role_id) ON DELETE CASCADE,
    permission_id INT NOT NULL REFERENCES permission (permission_id) ON DELETE CASCADE,
    PRIMARY KEY (role_id, permission_id)
);

-- "user" is a reserved word in Postgres, so it must always be quoted.
CREATE TABLE "user" (
    user_id    INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id INT NOT NULL REFERENCES company (company_id),
    role_id    INT NOT NULL REFERENCES role (role_id),
    name       TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE,
    password   TEXT,
    status     TEXT NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login TIMESTAMPTZ
);

CREATE TABLE location (
    location_id   INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id    INT NOT NULL REFERENCES company (company_id),
    location_name TEXT NOT NULL,
    address       TEXT,
    latitude      DOUBLE PRECISION,
    longitude     DOUBLE PRECISION,
    description   TEXT,
    status        TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE document (
    document_id   INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_id    INT NOT NULL REFERENCES company (company_id),
    uploaded_by   INT NOT NULL REFERENCES "user" (user_id),
    document_name TEXT NOT NULL,
    document_type TEXT,
    file_path     TEXT,
    content       TEXT,
    status        TEXT NOT NULL DEFAULT 'active',
    uploaded_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE dashboard (
    dashboard_id   INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id        INT NOT NULL REFERENCES "user" (user_id),
    dashboard_name TEXT NOT NULL,
    description    TEXT,
    configuration  JSONB,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE device (
    device_id         INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    location_id       INT NOT NULL REFERENCES location (location_id),
    device_name       TEXT NOT NULL,
    serial_no         TEXT UNIQUE,
    device_type       TEXT,
    status            TEXT NOT NULL DEFAULT 'active',
    firmware_version  TEXT,
    installation_date TIMESTAMPTZ,
    last_seen         TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE sensor (
    sensor_id        INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    device_id        INT NOT NULL REFERENCES device (device_id),
    sensor_type      TEXT NOT NULL,
    sensor_name      TEXT NOT NULL,
    unit             TEXT,
    status           TEXT NOT NULL DEFAULT 'active',
    calibration_date TIMESTAMPTZ,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE sensor_reading (
    reading_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sensor_id       INT NOT NULL REFERENCES sensor (sensor_id),
    recorded_at     TIMESTAMPTZ NOT NULL,
    value           DOUBLE PRECISION NOT NULL,
    unit            TEXT,
    quality_status  TEXT,
    timeframe       TEXT,
    anomaly_tagging TEXT
);

CREATE TABLE model (
    model_id      INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    model_name    TEXT NOT NULL,
    model_type    TEXT,
    version       TEXT,
    provider      TEXT,
    configuration JSONB,
    status        TEXT NOT NULL DEFAULT 'active',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE vds (
    vds_id      INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    model_id    INT NOT NULL REFERENCES model (model_id),
    name        TEXT NOT NULL,
    description TEXT,
    version     TEXT,
    status      TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE vbi (
    vbi_id      INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    model_id    INT NOT NULL REFERENCES model (model_id),
    name        TEXT NOT NULL,
    description TEXT,
    version     TEXT,
    status      TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE conversation (
    conversation_id    INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id            INT NOT NULL REFERENCES "user" (user_id),
    model_id           INT REFERENCES model (model_id),
    conversation_title TEXT,
    conversation_type  TEXT,
    started_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_activity      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE message (
    message_id      INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conversation_id INT NOT NULL REFERENCES conversation (conversation_id) ON DELETE CASCADE,
    model_id        INT REFERENCES model (model_id),
    sender_type     TEXT NOT NULL,
    message_content TEXT NOT NULL,
    timestamp       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE chat_session (
    session_id      INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conversation_id INT NOT NULL REFERENCES conversation (conversation_id) ON DELETE CASCADE,
    message_id      INT REFERENCES message (message_id),
    started_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at        TIMESTAMPTZ,
    status          TEXT NOT NULL DEFAULT 'active',
    total_tokens    INT NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- FK columns Postgres doesn't index automatically, plus the hot time-series lookup.
CREATE INDEX ON sensor_reading (sensor_id, recorded_at DESC);
CREATE INDEX ON "user" (company_id);
CREATE INDEX ON location (company_id);
CREATE INDEX ON device (location_id);
CREATE INDEX ON sensor (device_id);
CREATE INDEX ON document (company_id);
CREATE INDEX ON conversation (user_id);
CREATE INDEX ON message (conversation_id);

COMMIT;
