BEGIN;

CREATE TABLE sites (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slug text NOT NULL UNIQUE CHECK (btrim(slug) <> ''),
    name text NOT NULL CHECK (btrim(name) <> '')
);

CREATE TABLE devices (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    site_id bigint NOT NULL REFERENCES sites (id),
    mobivisor_device_id text NOT NULL UNIQUE CHECK (btrim(mobivisor_device_id) <> ''),
    name text NOT NULL CHECK (btrim(name) <> ''),
    monitored boolean NOT NULL DEFAULT true
);

CREATE INDEX devices_site_id_idx ON devices (site_id);

CREATE TABLE device_observations (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    device_id bigint NOT NULL REFERENCES devices (id),
    source text NOT NULL CHECK (btrim(source) <> ''),
    observed_at timestamptz NOT NULL,
    device_reported_at timestamptz,
    operating_system text,
    agent_version text
);

CREATE INDEX device_observations_device_time_idx
    ON device_observations (device_id, observed_at DESC, id DESC);

COMMIT;
