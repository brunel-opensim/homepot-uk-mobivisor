import json
import re
import unittest
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote, urlencode
from wsgiref.util import setup_testing_defaults

import psycopg

from homepot.mobivisor.app import SESSION_COOKIE_NAME, create_app
from homepot.mobivisor.auth import (
    create_session,
    csrf_token,
    hash_password,
    read_session,
)
from homepot.mobivisor.config import Config
from homepot.mobivisor.provider import DeviceMissing, Inventory, ProviderUnavailable

SITE_SLUG = "routes-test-restaurant"
SITE_NAME = "Routes Test Restaurant"
DEVICE_ID_1 = "routes-dev-1"
DEVICE_ID_2 = "routes-dev-2"
DEVICE_ID_3 = "routes-dev-3"
DEVICE_ID_4 = "routes-dev-4"
DEVICE_NAME_1 = "Route Device 1"
DEVICE_NAME_2 = "Route Device 2"
DEVICE_NAME_3 = "Route Device 3"
DEVICE_NAME_4 = "Café Device"
ALL_DEVICE_IDS = (DEVICE_ID_1, DEVICE_ID_2, DEVICE_ID_3, DEVICE_ID_4)

SESSION_SECRET = "test-session-secret-with-at-least-thirty-two-chars"
TEST_EMAIL = "routes-test@example.com"
TEST_PASSWORD = "routes-test-password"
LOGIN_EMAIL = "login-test@example.com"
AUTH_SESSION = ""

CONFIG = Config(
    site_slug=SITE_SLUG, log_dir=Path("logs"), session_secret=SESSION_SECRET
)
LIVE_CONFIG = Config(
    site_slug=SITE_SLUG,
    log_dir=Path("logs"),
    mobivisor_base_url="https://example.invalid",
    mobivisor_token="test-token",
    session_secret=SESSION_SECRET,
)


def request(app, path, method="GET", body=b"", environ_overrides=None, auth=True):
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
    if auth:
        environ["HTTP_COOKIE"] = f"{SESSION_COOKIE_NAME}={AUTH_SESSION}"
    if environ_overrides:
        environ.update(environ_overrides)
    result: dict[str, object] = {}

    def start_response(status, headers):
        result["status"] = status
        result["headers"] = headers

    response = b"".join(app(environ, start_response)).decode()
    return result["status"], response, result["headers"]


def post_form(app, path, form, auth=True):
    if auth:
        form = {**form, "csrf_token": csrf_token(AUTH_SESSION, SESSION_SECRET)}
    return request(
        app,
        path,
        method="POST",
        body=urlencode(form).encode(),
        auth=auth,
    )


def first_session_cookie(headers):
    for name, value in headers:
        if name == "Set-Cookie" and value.startswith(f"{SESSION_COOKIE_NAME}="):
            return value.split(";", 1)[0]
    raise AssertionError("session cookie not set")


def login_form_token(body):
    match = re.search(r'name="csrf_token" value="([^"]+)"', body)
    if match is None:
        raise AssertionError("login CSRF token not rendered")
    return match.group(1)


def login_request(app, csrf, cookie, password=TEST_PASSWORD):
    return request(
        app,
        "/login",
        method="POST",
        body=urlencode(
            {"email": LOGIN_EMAIL, "password": password, "csrf_token": csrf}
        ).encode(),
        environ_overrides={"HTTP_COOKIE": cookie},
        auth=False,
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
            "name": DEVICE_NAME_1,
            "user": "operator",
            "environment": "restaurant",
            "model": "OptiPlex",
            "operating_system": "10.0.19045",
            "last_management_update": "2026-01-02T00:00:00+00:00",
        },
        {
            "device_id": DEVICE_ID_2,
            "name": DEVICE_NAME_2,
            "user": "operator",
            "environment": "restaurant",
            "model": "OptiPlex",
            "operating_system": "10.0.19045",
            "last_management_update": "2026-01-02T00:00:00+00:00",
        },
        {
            "device_id": DEVICE_ID_3,
            "name": DEVICE_NAME_3,
            "user": "operator",
            "environment": "restaurant",
            "model": "OptiPlex",
            "operating_system": "10.0.19045",
            "last_management_update": "2026-01-02T00:00:00+00:00",
        },
    ]


class LoginTest(unittest.TestCase):
    user_id: int

    @classmethod
    def setUpClass(cls):
        with psycopg.connect("") as conn:
            conn.execute(
                """
                INSERT INTO users (email, password_hash) VALUES (%s, %s)
                ON CONFLICT (email) DO UPDATE SET password_hash = EXCLUDED.password_hash
                """,
                (LOGIN_EMAIL, hash_password(TEST_PASSWORD)),
            )
            row = conn.execute(
                "SELECT id FROM users WHERE email = %s", (LOGIN_EMAIL,)
            ).fetchone()
            assert row is not None
            cls.user_id = row[0]

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect("") as conn:
            conn.execute("DELETE FROM users WHERE email = %s", (LOGIN_EMAIL,))

    def login_page(self, app):
        status, body, headers = request(app, "/login", auth=False)
        self.assertEqual(status, "200 OK")
        self.assertIn('action="/login"', body)
        self.assertNotIn('action="/register"', body)
        return login_form_token(body), first_session_cookie(headers)

    def authenticate_test_user(self, app):
        csrf, cookie = self.login_page(app)
        status, _, headers = login_request(app, csrf, cookie)
        self.assertEqual(status, "303 See Other")
        self.assertEqual(headers[-1], ("Location", "/dashboard"))
        session_cookie = first_session_cookie(headers)
        return session_cookie, session_cookie.split("=", 1)[1]

    def test_login_sets_signed_session_and_logout_clears_it(self):
        app = create_app(lookup, config=CONFIG)
        session_cookie, session_value = self.authenticate_test_user(app)
        self.assertEqual(read_session(session_value, SESSION_SECRET), self.user_id)

        status, _, headers = request(
            app,
            "/logout",
            method="POST",
            body=urlencode(
                {"csrf_token": csrf_token(session_value, SESSION_SECRET)}
            ).encode(),
            environ_overrides={"HTTP_COOKIE": session_cookie},
            auth=False,
        )
        self.assertEqual(status, "303 See Other")
        self.assertEqual(headers[-1], ("Location", "/login"))
        self.assertTrue(
            any("Max-Age=0" in value for _, value in headers if isinstance(value, str))
        )

    def test_root_redirects_authenticated_users_to_dashboard(self):
        app = create_app(lookup, config=CONFIG)
        session_cookie, _ = self.authenticate_test_user(app)
        status, _, headers = request(
            app,
            "/",
            environ_overrides={"HTTP_COOKIE": session_cookie},
            auth=False,
        )
        self.assertEqual(status, "303 See Other")
        self.assertEqual(headers[-1], ("Location", "/dashboard"))

    def test_bad_credentials_and_csrf_are_rejected(self):
        app = create_app(lookup, config=CONFIG)
        csrf, cookie = self.login_page(app)
        status, body, _ = login_request(app, csrf, cookie, password="wrong-password")
        self.assertEqual(status, "401 Unauthorized")
        self.assertIn("Invalid email or password", body)

        csrf, cookie = self.login_page(app)
        status, body, _ = login_request(app, "bad-token", cookie)
        self.assertEqual(status, "403 Forbidden")
        self.assertIn("Invalid login request", body)

    def test_protected_routes_require_login(self):
        app = create_app(lookup, config=CONFIG)
        status, _, headers = request(app, "/", auth=False)
        self.assertEqual(status, "303 See Other")
        self.assertEqual(headers[-1], ("Location", "/login"))

        status, body, _ = request(app, "/api/devices", auth=False)
        self.assertEqual(status, "401 Unauthorized")
        self.assertEqual(json.loads(body)["error"], "Log in required")

        session_cookie, _ = self.authenticate_test_user(app)
        status, _, _ = request(
            app,
            "/devices",
            method="POST",
            body=urlencode({"device_id": "x"}).encode(),
            environ_overrides={"HTTP_COOKIE": session_cookie},
            auth=False,
        )
        self.assertEqual(status, "403 Forbidden")


class RouteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global AUTH_SESSION
        with psycopg.connect("") as conn:
            conn.execute(
                """
                INSERT INTO users (email, password_hash) VALUES (%s, %s)
                ON CONFLICT (email) DO UPDATE SET password_hash = EXCLUDED.password_hash
                """,
                (TEST_EMAIL, hash_password(TEST_PASSWORD)),
            )
            row = conn.execute(
                "SELECT id FROM users WHERE email = %s", (TEST_EMAIL,)
            ).fetchone()
            assert row is not None
            user_id = row[0]
        AUTH_SESSION = create_session(user_id, SESSION_SECRET)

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
                (DEVICE_ID_1, DEVICE_NAME_1),
                (DEVICE_ID_2, DEVICE_NAME_2),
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
            conn.execute("DELETE FROM users WHERE email = %s", (TEST_EMAIL,))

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

    def observation_count(self, db_id):
        with psycopg.connect("") as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM device_observations WHERE device_id = %s",
                (db_id,),
            ).fetchone()
        if row is None:
            raise AssertionError(f"no count for device id: {db_id}")
        return row[0]

    def test_dashboard_filters_monitored_devices_and_has_navigation(self):
        app = create_app(lookup, config=CONFIG)
        status, body, _ = request(app, "/dashboard")
        self.assertEqual(status, "200 OK")
        self.assertIn(DEVICE_NAME_1, body)
        self.assertIn(DEVICE_NAME_2, body)
        self.assertIn('<a href="/dashboard">Dashboard</a>', body)
        self.assertIn('<a href="/discover">Discover</a>', body)
        self.assertIn("Monitored devices reported by MobiVisor.", body)
        self.assertIn("Last management update", body)
        self.assertIn("2026-01-02T00:00:00+00:00", body)
        self.assertIn("(JSON)", body)
        self.assertIn(f'href="/devices/{quote(DEVICE_NAME_1, safe="")}/history"', body)

        status, body, _ = request(app, "/api/devices")
        self.assertEqual(status, "200 OK")
        data = json.loads(body)
        self.assertEqual(
            [item["name"] for item in data], [DEVICE_NAME_1, DEVICE_NAME_2]
        )
        self.assertEqual(data[0]["last_management_update"], "2026-01-02T00:00:00+00:00")

        db_id = self.device_db_id(DEVICE_ID_2)
        status, _, headers = post_form(app, "/devices/remove", {"db_id": str(db_id)})
        self.assertEqual(status, "303 See Other")
        self.assertEqual(headers[-1], ("Location", "/dashboard"))

        status, body, _ = request(app, "/dashboard")
        self.assertEqual(status, "200 OK")
        self.assertIn(DEVICE_NAME_1, body)
        self.assertNotIn(DEVICE_NAME_2, body)
        status, body, _ = request(app, "/api/devices")
        self.assertEqual([item["name"] for item in json.loads(body)], [DEVICE_NAME_1])
        self.assertEqual(self.device_state(DEVICE_ID_2), (DEVICE_NAME_2, False))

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
            self.assertIn('<a href="/dashboard">Dashboard</a>', body)

            status, _, headers = post_form(
                app,
                "/devices",
                {
                    "site": SITE_SLUG,
                    "device_id": DEVICE_ID_3,
                    "name": DEVICE_NAME_3,
                },
            )
            self.assertEqual(status, "303 See Other")
            self.assertEqual(headers[-1], ("Location", "/discover"))
            self.assertEqual(self.device_state(DEVICE_ID_3), (DEVICE_NAME_3, True))

            status, body, _ = request(app, "/api/discover")
            self.assertEqual([item["mapped"] for item in json.loads(body)], [True] * 3)

            db_id = self.device_db_id(DEVICE_ID_3)
            status, _, _ = post_form(app, "/devices/remove", {"db_id": str(db_id)})
            self.assertEqual(status, "303 See Other")
            self.assertEqual(self.device_state(DEVICE_ID_3), (DEVICE_NAME_3, False))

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
                    "name": DEVICE_NAME_3,
                },
            )
            self.assertEqual(status, "303 See Other")
            self.assertEqual(self.device_state(DEVICE_ID_3), (DEVICE_NAME_3, True))

    def test_device_history_page_and_json(self):
        app = create_app(lookup, config=CONFIG)
        self.assertEqual(request(app, "/dashboard")[0], "200 OK")
        self.assertEqual(request(app, "/dashboard")[0], "200 OK")
        status, body, _ = request(app, f"/devices/{DEVICE_NAME_1}/history")
        self.assertEqual(status, "200 OK")
        self.assertIn(f"Device {DEVICE_NAME_1} information.", body)
        self.assertIn("Lookup time (UTC)", body)
        self.assertIn("Last management update", body)
        self.assertIn("2026-01-02T00:00:00+00:00", body)
        self.assertIn("routes-agent-1", body)
        self.assertNotIn("Routes Test Restaurant", body)

        status, body, _ = request(
            app, f"/devices/{DEVICE_NAME_1}/history?site={SITE_SLUG}"
        )
        self.assertEqual(status, "200 OK")
        self.assertIn(f"Device {DEVICE_NAME_1} information.", body)
        status, body, _ = request(
            app, f"/devices/{DEVICE_NAME_1}/history?site=missing-site"
        )
        self.assertEqual(status, "404 Not Found")
        self.assertIn("Device not found", body)

        status, body, _ = request(app, f"/api/devices/{DEVICE_NAME_1}?site={SITE_SLUG}")
        self.assertEqual(status, "200 OK")
        data = json.loads(body)
        self.assertEqual(data["name"], DEVICE_NAME_1)
        self.assertEqual(data["last_management_update"], "2026-01-02T00:00:00+00:00")

        status, body, _ = request(
            app, f"/api/devices/{DEVICE_NAME_1}/history?site={SITE_SLUG}"
        )
        self.assertEqual(status, "200 OK")
        history = json.loads(body)
        self.assertGreaterEqual(len(history), 2)
        self.assertEqual(history[0]["source"], "routes_test")
        self.assertIn("observed_at", history[0])
        self.assertEqual(
            history[0]["last_management_update"], "2026-01-02T00:00:00+00:00"
        )

        status, body, _ = request(app, f"/api/devices/Unknown Device?site={SITE_SLUG}")
        self.assertEqual(status, "404 Not Found")
        self.assertEqual(json.loads(body)["error"], "Device not found")

    def test_legacy_terminal_paths_remain_compatible(self):
        app = create_app(lookup, config=CONFIG)
        self.assertEqual(request(app, "/dashboard")[0], "200 OK")

        status, _, headers = request(
            app, f"/terminals/{DEVICE_NAME_1}?site={SITE_SLUG}"
        )
        self.assertEqual(status, "303 See Other")
        self.assertEqual(
            headers[-1],
            (
                "Location",
                f"/devices/{quote(DEVICE_NAME_1, safe='')}/history?site={SITE_SLUG}",
            ),
        )

        status, body, _ = request(app, "/api/terminals")
        self.assertEqual(status, "200 OK")
        self.assertEqual(
            [item["name"] for item in json.loads(body)],
            [DEVICE_NAME_1, DEVICE_NAME_2],
        )

        status, body, _ = request(
            app, f"/api/terminals/{DEVICE_NAME_1}?site={SITE_SLUG}"
        )
        self.assertEqual(status, "200 OK")
        self.assertEqual(json.loads(body)["name"], DEVICE_NAME_1)

        status, body, _ = request(
            app, f"/api/terminals/{DEVICE_NAME_1}/history?site={SITE_SLUG}"
        )
        self.assertEqual(status, "200 OK")
        self.assertGreaterEqual(len(json.loads(body)), 1)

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
            f"/api/devices/{DEVICE_NAME_1}/history?site={SITE_SLUG}",
        )
        self.assertEqual(status, "200 OK")
        self.assertEqual(len(json.loads(body)), 20)

    def test_discovery_requires_live_configuration(self):
        app = create_app(lookup, config=CONFIG)
        status, body, _ = request(app, "/api/discover")
        self.assertEqual(status, "503 Service Unavailable")
        self.assertEqual(json.loads(body)["error"], "Live adapter not configured")

    def test_malformed_post_bodies_return_bad_request(self):
        app = create_app(lookup, config=CONFIG)
        cases = (
            ("/devices", b"", {"CONTENT_LENGTH": "not-a-number"}),
            ("/devices", b"", {"CONTENT_LENGTH": "-1"}),
            ("/devices", b"\xff\xfe", None),
            ("/devices/remove", b"\xff\xfe", None),
        )
        for path, body, overrides in cases:
            with self.subTest(path=path, body=body, overrides=overrides):
                status, _, _ = request(
                    app,
                    path,
                    method="POST",
                    body=body,
                    environ_overrides=overrides,
                )
                self.assertEqual(status, "400 Bad Request")
        status, _, _ = post_form(app, "/devices/remove", {"db_id": "not-an-int"})
        self.assertEqual(status, "400 Bad Request")

    def test_one_missing_device_does_not_fail_the_whole_site(self):
        def partial_lookup(device_id: str) -> Inventory:
            if device_id == DEVICE_ID_1:
                raise DeviceMissing
            return lookup(device_id)

        app = create_app(partial_lookup, config=CONFIG)
        status, body, _ = request(app, "/dashboard")
        self.assertEqual(status, "200 OK")
        self.assertNotIn(DEVICE_NAME_1, body)
        self.assertIn(DEVICE_NAME_2, body)

        status, body, _ = request(app, "/api/devices")
        self.assertEqual(status, "200 OK")
        self.assertEqual([item["name"] for item in json.loads(body)], [DEVICE_NAME_2])

        status, body, _ = request(app, f"/api/devices/{DEVICE_NAME_1}?site={SITE_SLUG}")
        self.assertEqual(status, "404 Not Found")
        self.assertEqual(json.loads(body)["error"], "Device not found")

    def test_single_device_json_only_looks_up_and_records_that_device(self):
        called = []

        def recording_lookup(device_id: str) -> Inventory:
            called.append(device_id)
            return lookup(device_id)

        device_id = self.device_db_id(DEVICE_ID_1)
        before = self.observation_count(device_id)

        app = create_app(recording_lookup, config=CONFIG)
        status, body, _ = request(app, f"/api/devices/{DEVICE_NAME_1}?site={SITE_SLUG}")
        self.assertEqual(status, "200 OK")
        self.assertEqual(json.loads(body)["name"], DEVICE_NAME_1)
        self.assertEqual(called, [DEVICE_ID_1])

        self.assertEqual(self.observation_count(device_id), before + 1)

    def test_non_ascii_device_names_work_in_links_and_routes(self):
        with psycopg.connect("") as conn:
            conn.execute(
                """
                INSERT INTO devices
                    (site_id, mobivisor_device_id, name, monitored)
                SELECT id, %s, %s, true FROM sites WHERE slug = %s
                """,
                (DEVICE_ID_4, DEVICE_NAME_4, SITE_SLUG),
            )

        app = create_app(lookup, config=CONFIG)
        status, body, _ = request(app, "/dashboard")
        self.assertEqual(status, "200 OK")
        self.assertIn(f'href="/devices/{quote(DEVICE_NAME_4, safe="")}/history"', body)

        status, body, _ = request(app, f"/devices/{DEVICE_NAME_4}/history")
        self.assertEqual(status, "200 OK")
        self.assertIn(f"Device {DEVICE_NAME_4} information.", body)

        status, body, _ = request(app, f"/api/devices/{DEVICE_NAME_4}?site={SITE_SLUG}")
        self.assertEqual(status, "200 OK")
        self.assertEqual(json.loads(body)["name"], DEVICE_NAME_4)

    def test_error_pages_show_a_message_and_navigation(self):
        app = create_app(lookup, config=CONFIG)
        for path, expected in (
            ("/does-not-exist", "Page not found"),
            ("/devices/Unknown Device/history", "Device not found"),
        ):
            with self.subTest(path=path):
                status, body, _ = request(app, path)
                self.assertEqual(status, "404 Not Found")
                self.assertIn(expected, body)
                self.assertIn('<a href="/dashboard">Dashboard</a>', body)

    def test_discovery_error_page_shows_provider_failure(self):
        app = create_app(lookup, config=LIVE_CONFIG)
        with patch(
            "homepot.mobivisor.app.list_mobivisor_devices",
            side_effect=ProviderUnavailable("network down"),
        ):
            status, body, _ = request(app, "/discover")
        self.assertEqual(status, "503 Service Unavailable")
        self.assertIn("Provider unavailable", body)
        self.assertIn('<a href="/dashboard">Dashboard</a>', body)


if __name__ == "__main__":
    unittest.main()
