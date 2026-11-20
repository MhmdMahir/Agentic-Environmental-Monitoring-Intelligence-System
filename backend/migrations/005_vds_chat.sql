BEGIN;

-- One row per VDS hypothesis chat. `session` is vds.hypothesis.Session.to_state() (NULL until the first message).
CREATE TABLE vds_chat (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner      TEXT NOT NULL,  -- Casdoor org
    username   TEXT NOT NULL,  -- Casdoor user name within the org
    title      TEXT NOT NULL DEFAULT '',
    state      TEXT NOT NULL DEFAULT 'new',
    session    JSONB,
    messages   JSONB NOT NULL DEFAULT '[]',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX vds_chat_user ON vds_chat (owner, username, updated_at DESC);

COMMIT;
