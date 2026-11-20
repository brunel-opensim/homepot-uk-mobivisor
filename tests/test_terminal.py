import json
import unittest
from datetime import UTC, datetime
from wsgiref.util import setup_testing_defaults

import psycopg

from homepot_uk_mobivisor.app import create_app
from homepot_uk_mobivisor.mobivisor import (
    DeviceMissing,
    Inventory,
    ProviderUnavailable,
    map_inventory,
)


def request(app, path, method="GET"):
    environ: dict[str, object] = {}
    setup_testing_defaults(environ)
    environ.update(PATH_INFO=path, REQUEST_METHOD=method)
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
        status, body = request(create_app(), "/api/terminal")
        self.assertEqual(status, "200 OK")
        data = json.loads(body)
        self.assertEqual(data["terminal"], "Windows POS 1")
        self.assertEqual(data["site"], "Demo Restaurant")
        self.assertIsNone(data["device_reported_at"])

        status, body = request(create_app(), "/")
        self.assertEqual(status, "200 OK")
        self.assertIn("Windows 11", body)
        self.assertIn("<dt>Last check-in</dt><dd>Unknown</dd>", body)
        self.assertIn("Synthetic MobiVisor data", body)
        before = observations()
        self.assertGreaterEqual(len(before), 2)
        self.assertEqual(before[-2][0].isoformat(), data["observed_at"])
        self.assertEqual(before[-1][1:], (None, "mobivisor_stub", "Windows 11"))

        def missing(_):
            raise DeviceMissing

        def unavailable(_):
            raise ProviderUnavailable

        for lookup, expected in (
            (missing, "404 Not Found"),
            (unavailable, "503 Service Unavailable"),
            (
                lambda device_id: map_inventory(
                    {"device_id": "unexpected"}, device_id
                ),
                "502 Bad Gateway",
            ),
            (
                lambda device_id: map_inventory(
                    {"device_id": device_id, "agent_version": 42}, device_id
                ),
                "502 Bad Gateway",
            ),
        ):
            with self.subTest(expected=expected):
                status, _ = request(create_app(lookup), "/api/terminal")
                self.assertEqual(status, expected)
                self.assertEqual(observations(), before)

        status, _ = request(create_app(), "/api/terminal", method="POST")
        self.assertEqual(status, "405 Method Not Allowed")
        self.assertEqual(observations(), before)

    def test_adapter_supplies_normalized_inventory(self):
        report_time = datetime(2026, 1, 1, tzinfo=UTC)

        def lookup(device_id: str) -> Inventory:
            self.assertEqual(device_id, "demo-pos-1")
            return Inventory("Windows 10", None, "test_adapter", report_time)

        status, body = request(create_app(lookup), "/api/terminal")
        self.assertEqual(status, "200 OK")
        data = json.loads(body)
        self.assertEqual(data["source"], "test_adapter")
        self.assertEqual(data["device_reported_at"], report_time.isoformat())
        self.assertEqual(
            observations()[-1][1:], (report_time, "test_adapter", "Windows 10")
        )

        status, body = request(create_app(lookup), "/")
        self.assertEqual(status, "200 OK")
        self.assertIn(report_time.isoformat(), body)
        self.assertIn("test_adapter", body)
