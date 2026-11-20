BEGIN;

DO $$
DECLARE
    test_site_id bigint;
    test_device_id bigint;
    fetched_at timestamptz := '2026-01-01 12:00:00+00';
    reported_at timestamptz := '2026-01-01 11:55:00+00';
BEGIN
    INSERT INTO sites (slug, name) VALUES ('test-site', 'Test restaurant')
        RETURNING id INTO test_site_id;
    INSERT INTO devices (site_id, mobivisor_device_id, name)
        VALUES (test_site_id, 'test-terminal', 'Test POS')
        RETURNING id INTO test_device_id;

    INSERT INTO device_observations (device_id, source, observed_at, device_reported_at)
        VALUES (test_device_id, 'mobivisor', fetched_at, NULL),
               (test_device_id, 'mobivisor', fetched_at, reported_at);

    IF NOT EXISTS (
        SELECT FROM device_observations
        WHERE device_id = test_device_id AND observed_at = fetched_at
          AND device_reported_at IS NULL
    ) OR NOT EXISTS (
        SELECT FROM device_observations
        WHERE device_id = test_device_id AND observed_at = fetched_at
          AND device_reported_at = reported_at
    ) THEN
        RAISE EXCEPTION 'Fetch time and device report time must be stored independently';
    END IF;

    BEGIN
        INSERT INTO devices (site_id, mobivisor_device_id, name)
            VALUES (test_site_id, 'test-terminal', 'Duplicate POS');
        RAISE EXCEPTION 'Duplicate provider ID was accepted';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;

    BEGIN
        INSERT INTO device_observations (device_id, source, observed_at)
            VALUES (-1, 'mobivisor', fetched_at);
        RAISE EXCEPTION 'Observation without a registered device was accepted';
    EXCEPTION WHEN foreign_key_violation THEN
        NULL;
    END;
END
$$;

ROLLBACK;
