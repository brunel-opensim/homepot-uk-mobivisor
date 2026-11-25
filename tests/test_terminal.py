import json
import unittest
from datetime import UTC, datetime
from pathlib import Path
from wsgiref.util import setup_testing_defaults

import psycopg

from homepot.mobivisor.app import SESSION_COOKIE_NAME, create_app
from homepot.mobivisor.auth import create_session
from homepot.mobivisor.config import Config
from homepot.mobivisor.provider import (
    DeviceMissing,
    Inventory,
    ProviderUnavailable,
    map_inventory,
)

SESSION_SECRET = "test-session-secret-with-at-least-thirty-two-chars"
AUTH_SESSION = create_session(1, SESSION_SECRET)
DEMO_CONFIG = Config(
    site_slug="demo-restaurant",
    host="127.0.0.1",
    port=8000,
    log_dir=Path("logs"),
    session_secret=SESSION_SECRET,
)


def request(app, path, method="GET"):
    environ: dict[str, object] = {}
    setup_testing_defaults(environ)
    environ.update(
        PATH_INFO=path,
        REQUEST_METHOD=method,
        HTTP_COOKIE=f"{SESSION_COOKIE_NAME}={AUTH_SESSION}",
    )
    result = {}

    def start_response(status, headers):
        result["status"] = status

    body = b"".join(app(environ, start_response)).decode()
    return result["status"], body


def observations():
    with psycopg.connect("") as conn:
        return conn.execute(
            """
            SELECT observed_at, device_reported_at, source, operating_system
            FROM device_observations
            ORDER BY id
            """
        ).fetchall()


class TerminalTest(unittest.TestCase):
    def test_success_and_failure_paths(self):
        status, body = request(create_app(config=DEMO_CONFIG), "/api/terminals")
        self.assertEqual(status, "200 OK")
        data = json.loads(body)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["terminal"], "Windows POS 1")
        self.assertEqual(data[0]["site"], "Demo Restaurant")
        self.assertIsNone(data[0]["device_reported_at"])

        status, body = request(create_app(config=DEMO_CONFIG), "/dashboard")
        self.assertEqual(status, "200 OK")
        self.assertIn("Windows 11", body)
        self.assertIn("Synthetic MobiVisor data", body)
        before = observations()
        self.assertGreaterEqual(len(before), 2)
        self.assertEqual(before[-2][0].isoformat(), data[0]["observed_at"])
        self.assertEqual(before[-1][1:], (None, "mobivisor_stub", "Windows 11"))

        def missing(_):
            raise DeviceMissing

        def unavailable(_):
            raise ProviderUnavailable

        def mismatched(device_id: str) -> Inventory:
            return map_inventory({"device_id": "unexpected"}, device_id)

        def malformed(device_id: str) -> Inventory:
            payload = {"device_id": device_id, "agent_version": 42}
            return map_inventory(payload, device_id)

        for lookup, expected in (
            (missing, "404 Not Found"),
            (unavailable, "503 Service Unavailable"),
            (mismatched, "502 Bad Gateway"),
            (malformed, "502 Bad Gateway"),
        ):
            with self.subTest(expected=expected):
                status, _ = request(
                    create_app(lookup, config=DEMO_CONFIG), "/api/terminals"
                )
                self.assertEqual(status, expected)
                self.assertEqual(observations(), before)

        status, _ = request(
            create_app(config=DEMO_CONFIG), "/api/terminals", method="POST"
        )
        self.assertEqual(status, "405 Method Not Allowed")
        self.assertEqual(observations(), before)

    def test_adapter_supplies_normalized_inventory(self):
        report_time = datetime(2026, 1, 1, tzinfo=UTC)

        def lookup(device_id: str) -> Inventory:
            self.assertEqual(device_id, "demo-pos-1")
            return Inventory("Windows 10", None, "test_adapter", report_time)

        status, body = request(create_app(lookup, config=DEMO_CONFIG), "/api/terminals")
        self.assertEqual(status, "200 OK")
        data = json.loads(body)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["source"], "test_adapter")
        self.assertEqual(data[0]["device_reported_at"], report_time.isoformat())
        expected = (report_time, "test_adapter", "Windows 10")
        self.assertEqual(observations()[-1][1:], expected)

        status, body = request(create_app(lookup, config=DEMO_CONFIG), "/dashboard")
        self.assertEqual(status, "200 OK")
        self.assertIn(report_time.isoformat(), body)
        self.assertIn("test_adapter", body)


if __name__ == "__main__":
    unittest.main()
