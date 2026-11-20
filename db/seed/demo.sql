BEGIN;
INSERT INTO sites (slug, name)
VALUES ('demo-restaurant', 'Demo Restaurant')
ON CONFLICT (slug) DO NOTHING;

INSERT INTO devices (site_id, mobivisor_device_id, name)
SELECT id, 'demo-pos-1', 'Windows POS 1' FROM sites WHERE slug = 'demo-restaurant'
ON CONFLICT (mobivisor_device_id) DO NOTHING;
COMMIT;
