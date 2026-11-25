BEGIN;

ALTER TABLE device_observations
    ADD COLUMN IF NOT EXISTS environment text,
    ADD COLUMN IF NOT EXISTS model text;

COMMIT;
