import json
import unittest
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote, urlencode
from wsgiref.util import setup_testing_defaults

import psycopg

from homepot.mobivisor.app import create_app
from homepot.mobivisor.config import Config
from homepot.mobivisor.provider import Inventory

SITE_SLUG = "routes-test-restaurant"
SITE_NAME = "Routes Test Restaurant"
DEVICE_ID_1 = "routes-dev-1"
DEVICE_ID_2 = "routes-dev-2"
DEVICE_ID_3 = "routes-dev-3"
TERMINAL_1 = "Route Terminal 1"
TERMINAL_2 = "Route Terminal 2"
TERMINAL_3 = "Route Terminal 3"
ALL_DEVICE_IDS = (DEVICE_ID_1, DEVICE_ID_2, DEVICE_ID_3)

CONFIG = Config(site_slug=SITE_SLUG, log_dir=Path("logs"))
LIVE_CONFIG = Config(
    site_slug=SITE_SLUG,
    log_dir=Path("logs"),
    mobivisor_base_url="https://example.invalid",
    mobivisor_token="test-token",
)


def request(app, path, method="GET", body=b""):
    if "?" in path:
        path, query = path.split("?", 1)
    else:
        query = ""
    environ: dict[str, object] = {}
    setup_testing_defaults(environ)
    environ.update(
        PATH_INFO=path,
        REQUEST_METHOD=method,
        QUERY_STRING=query,
        CONTENT_LENGTH=str(len(body)),
        **{"wsgi.input": BytesIO(body)},
    )
    result: dict[str, object] = {}

    def start_response(status, headers):
        result["status"] = status
        result["headers"] = headers

    response = b"".join(app(environ, start_response)).decode()
    return result["status"], response, result["headers"]


def post_form(app, path, form):
    return request(
        app,
        path,
        method="POST",
        body=urlencode(form).encode(),
    )


def lookup(device_id: str) -> Inventory:
    return Inventory(
        "Windows 11",
        "routes-agent-1",
        "routes_test",
        datetime(2026, 1, 1, tzinfo=UTC),
        datetime(2026, 1, 2, tzinfo=UTC),
    )


def discovered_devices():
    return [
        {
            "device_id": DEVICE_ID_1,
            "name": TERMINAL_1,
            "user": "operator",
            "environment": "restaurant",
            "model": "OptiPlex",
            "operating_system": "10.0.19045",
            "last_management_update": "2026-01-02T00:00:00+00:00",
        },
        {
            "device_id": DEVICE_ID_2,
            "name": TERMINAL_2,
            "user": "operator",
            "environment": "restaurant",
            "model": "OptiPlex",
            "operating_system": "10.0.19045",
            "last_management_update": "2026-01-02T00:00:00+00:00",
        },
        {
            "device_id": DEVICE_ID_3,
            "name": TERMINAL_3,
            "user": "operator",
            "environment": "restaurant",
            "model": "OptiPlex",
            "operating_system": "10.0.19045",
            "last_management_update": "2026-01-02T00:00:00+00:00",
        },
    ]


class RouteTest(unittest.TestCase):
    def setUp(self):
        with psycopg.connect("") as conn:
            conn.execute(
                """
                DELETE FROM device_observations WHERE device_id IN (
                    SELECT id FROM devices WHERE mobivisor_device_id = ANY(%s)
                )
                """,
                (list(ALL_DEVICE_IDS),),
            )
            conn.execute(
                "DELETE FROM devices WHERE mobivisor_device_id = ANY(%s)",
                (list(ALL_DEVICE_IDS),),
            )
            conn.execute(
                "INSERT INTO sites (slug, name) VALUES (%s, %s) "
                "ON CONFLICT (slug) DO NOTHING",
                (SITE_SLUG, SITE_NAME),
            )
            for device_id, name in (
                (DEVICE_ID_1, TERMINAL_1),
                (DEVICE_ID_2, TERMINAL_2),
            ):
                conn.execute(
                    """
                    INSERT INTO devices
                        (site_id, mobivisor_device_id, name, monitored)
                    SELECT id, %s, %s, true FROM sites WHERE slug = %s
                    """,
                    (device_id, name, SITE_SLUG),
                )

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect("") as conn:
            conn.execute(
                """
                DELETE FROM device_observations WHERE device_id IN (
                    SELECT id FROM devices WHERE mobivisor_device_id = ANY(%s)
                )
                """,
                (list(ALL_DEVICE_IDS),),
            )
            conn.execute(
                "DELETE FROM devices WHERE mobivisor_device_id = ANY(%s)",
                (list(ALL_DEVICE_IDS),),
            )
            conn.execute("DELETE FROM sites WHERE slug = %s", (SITE_SLUG,))

    def device_state(self, device_id):
        with psycopg.connect("") as conn:
            return conn.execute(
                """
                SELECT name, monitored FROM devices
                WHERE mobivisor_device_id = %s
                """,
                (device_id,),
            ).fetchone()

    def device_db_id(self, device_id):
        with psycopg.connect("") as conn:
            row = conn.execute(
                "SELECT id FROM devices WHERE mobivisor_device_id = %s", (device_id,)
            ).fetchone()
        if row is None:
            raise AssertionError(f"device not found: {device_id}")
        return row[0]

    def test_dashboard_filters_monitored_devices_and_has_navigation(self):
        app = create_app(lookup, config=CONFIG)
        status, body, _ = request(app, "/")
        self.assertEqual(status, "200 OK")
        self.assertIn(TERMINAL_1, body)
        self.assertIn(TERMINAL_2, body)
        self.assertIn('<a href="/">Dashboard</a>', body)
        self.assertIn('<a href="/discover">Discover</a>', body)
        self.assertIn("Monitored terminals reported by MobiVisor.", body)
        self.assertIn("Last management update", body)
        self.assertIn("2026-01-02T00:00:00+00:00", body)
        self.assertIn("(JSON)", body)

        status, body, _ = request(app, "/api/terminals")
        self.assertEqual(status, "200 OK")
        data = json.loads(body)
        self.assertEqual([item["terminal"] for item in data], [TERMINAL_1, TERMINAL_2])
        self.assertEqual(data[0]["last_management_update"], "2026-01-02T00:00:00+00:00")

        db_id = self.device_db_id(DEVICE_ID_2)
        status, _, headers = post_form(app, "/devices/remove", {"db_id": str(db_id)})
        self.assertEqual(status, "303 See Other")
        self.assertEqual(headers[-1], ("Location", "/"))

        status, body, _ = request(app, "/")
        self.assertEqual(status, "200 OK")
        self.assertIn(TERMINAL_1, body)
        self.assertNotIn(TERMINAL_2, body)
        status, body, _ = request(app, "/api/terminals")
        self.assertEqual([item["terminal"] for item in json.loads(body)], [TERMINAL_1])
        self.assertEqual(self.device_state(DEVICE_ID_2), (TERMINAL_2, False))

    def test_discovery_mapped_flag_add_and_re_enable(self):
        app = create_app(lookup, config=LIVE_CONFIG)
        with patch(
            "homepot.mobivisor.app.list_mobivisor_devices",
            return_value=discovered_devices(),
        ):
            status, body, _ = request(app, "/api/discover")
            self.assertEqual(status, "200 OK")
            data = json.loads(body)
            self.assertEqual([item["mapped"] for item in data], [True, True, False])

            status, body, _ = request(app, "/discover")
            self.assertEqual(status, "200 OK")
            self.assertNotIn("Mapped locally", body)
            self.assertIn(">Mapped<", body)
            self.assertIn('<button type="submit">Add</button>', body)
            self.assertIn('<a href="/">Dashboard</a>', body)

            status, _, headers = post_form(
                app,
                "/devices",
                {
                    "site": SITE_SLUG,
                    "device_id": DEVICE_ID_3,
                    "name": TERMINAL_3,
                },
            )
            self.assertEqual(status, "303 See Other")
            self.assertEqual(headers[-1], ("Location", "/discover"))
            self.assertEqual(self.device_state(DEVICE_ID_3), (TERMINAL_3, True))

            status, body, _ = request(app, "/api/discover")
            self.assertEqual([item["mapped"] for item in json.loads(body)], [True] * 3)

            db_id = self.device_db_id(DEVICE_ID_3)
            status, _, _ = post_form(app, "/devices/remove", {"db_id": str(db_id)})
            self.assertEqual(status, "303 See Other")
            self.assertEqual(self.device_state(DEVICE_ID_3), (TERMINAL_3, False))

            status, body, _ = request(app, "/api/discover")
            self.assertEqual(
                [item["mapped"] for item in json.loads(body)], [True, True, False]
            )

            status, _, _ = post_form(
                app,
                "/devices",
                {
                    "site": SITE_SLUG,
                    "device_id": DEVICE_ID_3,
                    "name": TERMINAL_3,
                },
            )
            self.assertEqual(status, "303 See Other")
            self.assertEqual(self.device_state(DEVICE_ID_3), (TERMINAL_3, True))

    def test_terminal_history_page_and_json(self):
        app = create_app(lookup, config=CONFIG)
        self.assertEqual(request(app, "/")[0], "200 OK")
        self.assertEqual(request(app, "/")[0], "200 OK")
        encoded = quote(TERMINAL_1)

        status, body, _ = request(app, f"/terminals/{encoded}")
        self.assertEqual(status, "200 OK")
        self.assertIn(f"Device {TERMINAL_1} information.", body)
        self.assertIn("Lookup time (UTC)", body)
        self.assertIn("routes-agent-1", body)
        self.assertNotIn("Routes Test Restaurant", body)

        status, body, _ = request(app, f"/api/terminals/{encoded}?site={SITE_SLUG}")
        self.assertEqual(status, "200 OK")
        data = json.loads(body)
        self.assertEqual(data["terminal"], TERMINAL_1)
        self.assertEqual(data["last_management_update"], "2026-01-02T00:00:00+00:00")

        status, body, _ = request(
            app, f"/api/terminals/{encoded}/history?site={SITE_SLUG}"
        )
        self.assertEqual(status, "200 OK")
        history = json.loads(body)
        self.assertGreaterEqual(len(history), 2)
        self.assertEqual(history[0]["source"], "routes_test")
        self.assertIn("observed_at", history[0])

        status, body, _ = request(
            app, f"/api/terminals/{quote('Unknown Terminal')}?site={SITE_SLUG}"
        )
        self.assertEqual(status, "404 Not Found")
        self.assertEqual(json.loads(body)["error"], "Terminal not found")

    def test_history_json_is_limited_to_twenty_records(self):
        app = create_app(lookup, config=CONFIG)
        device_id = self.device_db_id(DEVICE_ID_1)
        with psycopg.connect("") as conn:
            for index in range(25):
                conn.execute(
                    """
                    INSERT INTO device_observations
                        (device_id, source, observed_at, operating_system)
                    VALUES (%s, 'routes_test', %s, 'Windows 11')
                    """,
                    (
                        device_id,
                        datetime(2026, 2, 1, tzinfo=UTC).replace(microsecond=index),
                    ),
                )

        status, body, _ = request(
            app,
            f"/api/terminals/{quote(TERMINAL_1)}/history?site={SITE_SLUG}",
        )
        self.assertEqual(status, "200 OK")
        self.assertEqual(len(json.loads(body)), 20)

    def test_discovery_requires_live_configuration(self):
        app = create_app(lookup, config=CONFIG)
        status, body, _ = request(app, "/api/discover")
        self.assertEqual(status, "503 Service Unavailable")
        self.assertEqual(json.loads(body)["error"], "Live adapter not configured")


if __name__ == "__main__":
    unittest.main()
