BEGIN;

ALTER TABLE device_observations
    ADD COLUMN IF NOT EXISTS last_management_update timestamptz;

COMMIT;
