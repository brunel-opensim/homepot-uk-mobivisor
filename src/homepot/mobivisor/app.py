"""Local dashboard and API for one configured site's devices."""

import json
import logging
from datetime import UTC, datetime
from html import escape
from http.cookies import CookieError, SimpleCookie
from urllib.parse import parse_qs, quote, urlencode
from wsgiref.simple_server import make_server

import psycopg

from .auth import (
    authenticate,
    create_session,
    csrf_token,
    read_session,
    validate_csrf,
)
from .config import Config, ConfigError, load_config
from .logging_config import configure_logging
from .provider import (
    DeviceMissing,
    DeviceProvider,
    InvalidResponse,
    Inventory,
    MobiVisorDeviceProvider,
    ProviderUnavailable,
    list_mobivisor_devices,
    lookup_demo_device,
)
from .tenant import EnvDefaultTenantResolver, TenantResolver

logger = logging.getLogger("homepot.mobivisor.app")

SESSION_COOKIE_NAME = "homepot_session"
LOGIN_CSRF_MAX_AGE = 10 * 60
DASHBOARD_PATH = "/dashboard"


class SiteMissing(Exception):
    """The configured site is not present in the local database."""


class BadRequest(Exception):
    """The request body or query could not be parsed."""


def read_form(environ) -> dict[str, list[str]]:
    """Parse a URL-encoded POST body, rejecting malformed input."""
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
        if length < 0:
            raise ValueError("negative content length")
        raw_body = environ["wsgi.input"].read(length).decode("utf-8")
    except (TypeError, ValueError, UnicodeDecodeError) as exc:
        raise BadRequest(str(exc)) from exc
    return parse_qs(raw_body)


def read_cookies(environ) -> dict[str, str]:
    """Read request cookies without exposing malformed cookie values."""
    cookie = SimpleCookie()
    try:
        cookie.load(environ.get("HTTP_COOKIE", ""))
    except CookieError:
        return {}
    return {name: morsel.value for name, morsel in cookie.items()}


def session_cookie_header(value: str, max_age: int, secure: bool) -> str:
    """Build the operator session cookie with browser-side protections."""
    parts = [
        f"{SESSION_COOKIE_NAME}={value}",
        "Path=/",
        "HttpOnly",
        "SameSite=Lax",
        f"Max-Age={max_age}",
    ]
    if secure:
        parts.append("Secure")
    return "; ".join(parts)


def redirect_response(start_response, location: str, cookies: list[str] | None = None):
    headers = [("Cache-Control", "no-store")]
    headers.extend(("Set-Cookie", value) for value in cookies or [])
    headers.append(("Location", location))
    start_response("303 See Other", headers)
    return [b""]


def named_path(path: str, prefix: str, suffix: str = "") -> str | None:
    """Return the name in ``prefix/<name><suffix>``, or None if it does not match."""
    marker = f"{prefix}/"
    if not path.startswith(marker):
        return None
    name = path[len(marker) :]
    if suffix:
        if not name.endswith(suffix):
            return None
        name = name[: -len(suffix)]
    return name or None


def observe_site(
    lookup: DeviceProvider,
    config: Config,
    site_slug: str,
    device_name: str | None = None,
):
    logger.debug("Resolving site=%s", site_slug)
    with psycopg.connect("", connect_timeout=5) as conn:
        site = conn.execute(
            "SELECT id, name FROM sites WHERE slug = %s", (site_slug,)
        ).fetchone()
        if site is None:
            logger.warning("Site not found slug=%s", site_slug)
            raise SiteMissing
        site_id, site_name = site
        devices = conn.execute(
            """
            SELECT id, name, mobivisor_device_id
            FROM devices
            WHERE site_id = %s
              AND monitored = true
              AND (%s::text IS NULL OR name = %s)
            ORDER BY id
            """,
            (site_id, device_name, device_name),
        ).fetchall()

        observations = []
        saw_invalid = False
        saw_missing = False
        for device_db_id, observed_device, provider_id in devices:
            try:
                inventory = lookup(provider_id)
            except DeviceMissing as exc:
                saw_missing = True
                logger.warning(
                    "Device lookup failed device=%s site=%s: %s",
                    observed_device,
                    site_name,
                    exc,
                )
                continue
            except InvalidResponse as exc:
                saw_invalid = True
                logger.warning(
                    "Device lookup failed device=%s site=%s: %s",
                    observed_device,
                    site_name,
                    exc,
                )
                continue
            except ProviderUnavailable as exc:
                logger.warning(
                    "Device lookup failed device=%s site=%s: %s",
                    observed_device,
                    site_name,
                    exc,
                )
                continue
            fetched_at = datetime.now(UTC)
            conn.execute(
                """
                INSERT INTO device_observations
                    (device_id, source, observed_at, device_reported_at,
                     operating_system, agent_version, last_management_update,
                     environment, model)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    device_db_id,
                    inventory.source,
                    fetched_at,
                    inventory.device_reported_at,
                    inventory.operating_system,
                    inventory.agent_version,
                    inventory.last_management_update,
                    inventory.environment,
                    inventory.model,
                ),
            )
            logger.info(
                "Observation recorded device=%s site=%s source=%s observed_at=%s",
                observed_device,
                site_name,
                inventory.source,
                fetched_at.isoformat(),
            )
            observations.append(
                {
                    "name": observed_device,
                    "device_id": provider_id,
                    "device_db_id": device_db_id,
                    "site": site_name,
                    "operating_system": inventory.operating_system,
                    "agent_version": inventory.agent_version,
                    "environment": inventory.environment,
                    "model": inventory.model,
                    "source": inventory.source,
                    "observed_at": fetched_at.isoformat(),
                    "device_reported_at": (
                        inventory.device_reported_at.isoformat()
                        if inventory.device_reported_at is not None
                        else None
                    ),
                    "last_management_update": (
                        inventory.last_management_update.isoformat()
                        if inventory.last_management_update is not None
                        else None
                    ),
                }
            )

        if devices and not observations:
            if saw_invalid:
                raise InvalidResponse
            if saw_missing:
                raise DeviceMissing
            raise ProviderUnavailable
    return site_name, observations


def observe_history(config: Config, site_slug: str, device_name: str):
    with psycopg.connect("", connect_timeout=5) as conn:
        row = conn.execute(
            """
            SELECT devices.id, devices.name, sites.name
            FROM devices JOIN sites ON sites.id = devices.site_id
            WHERE sites.slug = %s AND devices.name = %s
            """,
            (site_slug, device_name),
        ).fetchone()
        if row is None:
            raise DeviceMissing
        device_id, name, site_name = row
        history = conn.execute(
            """
            SELECT observed_at, device_reported_at, source,
                   operating_system, agent_version, last_management_update,
                   environment, model
            FROM device_observations
            WHERE device_id = %s
            ORDER BY observed_at DESC, id DESC
            LIMIT 20
            """,
            (device_id,),
        ).fetchall()
    return (
        site_name,
        name,
        [
            {
                "observed_at": item[0].isoformat(),
                "device_reported_at": (
                    item[1].isoformat() if item[1] is not None else None
                ),
                "source": item[2],
                "operating_system": item[3],
                "agent_version": item[4],
                "last_management_update": (
                    item[5].isoformat() if item[5] is not None else None
                ),
                "environment": item[6],
                "model": item[7],
            }
            for item in history
        ],
    )


PAGE_STYLE = """<style>
body { margin: 2rem auto; padding: 0 1rem; max-width: 100%;
       font: 1rem/1.5 system-ui, sans-serif; color: #15283a; background: #f5f8fb; }
main { padding: 1.5rem; border: 1px solid #cbd5e1;
       width: 80%;
       margin: 0 auto;
       overflow-x: auto;
       border-radius: 12px; background: white;
       box-shadow: 0 10px 30px rgba(15, 23, 42, .08); }
table { width: 100%; border-collapse: collapse; table-layout: fixed; }
th, td { word-break: break-word; }
th.action, td.action { white-space: nowrap; width: 6rem; }
th, td { overflow-wrap: anywhere; }
th, td { padding: .5rem; border-bottom: 1px solid #e2e8f0; text-align: left; }
tbody tr:hover { background: #f8fafc; }
th { font-weight: 600; background: #e2e8f0; }
nav { margin-bottom: 1rem; }
nav a { margin-right: .75rem; }
nav form { display: inline; margin: 0; }
nav button { background: none; border: 0; color: #1d4ed8; cursor: pointer;
             font: inherit; padding: 0; text-decoration: underline; }
label { display: block; margin-top: .75rem; }
input[type="email"], input[type="password"] { width: min(100%, 24rem);
        padding: .5rem; box-sizing: border-box; }
form button { margin-top: 1rem; cursor: pointer; }
</style>"""


def csrf_input(token: str) -> str:
    return f'<input type="hidden" name="csrf_token" value="{escape(token)}">'


def navigation(csrf: str = "") -> str:
    links = (
        f'<a href="{DASHBOARD_PATH}">Dashboard</a> '
        '| <a href="/discover">Discover</a>'
    )
    if csrf:
        links += (
            ' | <form method="post" action="/logout" style="display:inline">'
            f"{csrf_input(csrf)}"
            '<button type="submit">Log out</button></form>'
        )
    return f"<nav>{links}</nav>"


def render_login(token: str, message: str = "") -> str:
    notice = f"<p>{escape(message)}</p>" if message else ""
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Log in | HOMEPOT UK</title>
{PAGE_STYLE}
<main><h1>HOMEPOT UK</h1>
<p>Log in to view monitored devices and device discovery.</p>
{notice}
<form method="post" action="/login">
{csrf_input(token)}
<label>Email address <input type="email" name="email" required
autocomplete="username"></label>
<label>Password <input type="password" name="password" required
autocomplete="current-password"></label>
<button type="submit">Log in</button>
</form></main></html>"""


def render_error(message: str, csrf: str = "") -> str:
    text = escape(message or "Request failed")
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>HOMEPOT UK</title>
{PAGE_STYLE}
<main>{navigation(csrf)}<p>{text}</p></main></html>"""


def _format_timestamp(value: object) -> str:
    """Render an ISO timestamp in a compact, human-readable UTC form."""
    if not isinstance(value, str) or not value:
        return "Unknown"
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return escape(value)
    if parsed.tzinfo is None:
        return escape(value)
    utc = parsed.astimezone(UTC)
    time_text = utc.strftime("%H:%M:%S")
    if utc.microsecond:
        time_text += f".{utc.microsecond // 1000:03d}"
    return f"{utc.day} {utc:%b} {utc:%Y}, {time_text} UTC"


def render_device_history(
    site_name: str, device_name: str, history: list[dict], csrf: str = ""
) -> str:
    rows = []
    for item in history:
        os_value = escape(item["operating_system"] or "Unknown")
        version = escape(item["agent_version"] or "Unknown")
        environment = escape(item.get("environment") or "Unknown")
        model = escape(item.get("model") or "Unknown")
        management_update = _format_timestamp(item.get("last_management_update"))
        rows.append(
            "<tr>"
            f"<td>{environment}</td><td>{model}</td>"
            f"<td>{os_value}</td><td>{version}</td>"
            f"<td>{management_update}</td></tr>"
        )
    body = (
        "".join(rows)
        if rows
        else ('<tr><td colspan="5">No observations yet.</td></tr>')
    )
    device = escape(device_name)
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{device} history | HOMEPOT UK</title>
{PAGE_STYLE}
<main>{navigation(csrf)}
<p>Device {device} information.</p>
<table><thead><tr><th>Environment</th><th>Model</th>
<th>Operating system</th><th>Agent version</th>
<th>Last management update</th></tr></thead>
<tbody>{body}</tbody></table></main></html>"""


def render_discovery(devices: list[dict], site_slug: str, csrf: str = "") -> str:
    rows = []
    for device in devices:
        device_id = escape(str(device.get("device_id") or "Unknown"))
        raw_device_id = str(device.get("device_id") or "")
        raw_name = str(device.get("name") or device.get("user") or raw_device_id)
        user = escape(str(device.get("user") or "Unknown"))
        environment = escape(str(device.get("environment") or "Unknown"))
        model = escape(str(device.get("model") or "Unknown"))
        os_value = escape(str(device.get("operating_system") or "Unknown"))
        updated = _format_timestamp(device.get("last_management_update"))
        if device.get("mapped"):
            action = "Mapped"
        else:
            action = (
                f'<form method="post" action="/devices" style="display:inline">'
                f'<input type="hidden" name="device_id" '
                f'value="{escape(raw_device_id)}">'
                f'<input type="hidden" name="name" value="{escape(raw_name)}">'
                f'<input type="hidden" name="site" value="{escape(site_slug)}">'
                f"{csrf_input(csrf)}"
                f'<button type="submit">Add</button></form>'
            )
        rows.append(
            "<tr>"
            f"<td>{device_id}</td><td>{user}</td>"
            f"<td>{environment}</td><td>{model}</td><td>{os_value}</td>"
            f'<td>{updated}</td><td class="action">{action}</td></tr>'
        )
    body = (
        "".join(rows) if rows else ('<tr><td colspan="7">No devices found.</td></tr>')
    )
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Device discovery | HOMEPOT UK</title>
{PAGE_STYLE}
<main>{navigation(csrf)}
<p>Devices reported by MobiVisor. Mapped devices are shown on
the dashboard.</p>
<table><thead><tr><th>Device ID</th><th>User</th><th>Environment</th>
<th>Model</th><th>OS</th><th>Last management update</th>
<th class="action">Action</th></tr></thead>
<tbody>{body}</tbody></table></main></html>"""


def render_site(
    site_name: str, observations: list[dict], site_slug: str = "", csrf: str = ""
) -> str:
    rows = []
    for observation in observations:
        name = escape(observation["name"])
        os_value = escape(observation["operating_system"] or "Unknown")
        version = escape(observation["agent_version"] or "Unknown")
        environment = escape(observation.get("environment") or "Unknown")
        model = escape(observation.get("model") or "Unknown")
        raw_name = observation["name"]
        detail_href = escape(f"/devices/{quote(raw_name, safe='')}/history")
        if site_slug:
            json_href = escape(
                f"/api/devices/{quote(raw_name, safe='')}"
                f"?site={quote(site_slug, safe='')}"
            )
        else:
            json_href = escape(f"/api/devices/{quote(raw_name, safe='')}")
        device_link = (
            f'<a href="{detail_href}">{name}</a> ' f'<a href="{json_href}">(JSON)</a>'
        )
        management_update = _format_timestamp(observation.get("last_management_update"))
        remove_form = (
            f'<form method="post" action="/devices/remove" style="display:inline">'
            f'<input type="hidden" name="db_id" value="{observation["device_db_id"]}">'
            f"{csrf_input(csrf)}"
            f'<button type="submit">Remove</button></form>'
        )
        rows.append(
            "<tr>"
            f"<td>{device_link}</td><td>{environment}</td><td>{model}</td>"
            f"<td>{os_value}</td><td>{version}</td>"
            f"<td>{management_update}</td>"
            f'<td class="action">{remove_form}</td></tr>'
        )
    body = (
        "".join(rows) if rows else ('<tr><td colspan="7">No devices found.</td></tr>')
    )
    site = escape(site_name)
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{site} | HOMEPOT UK</title>
{PAGE_STYLE}
<main>{navigation(csrf)}
<p>Monitored devices reported by MobiVisor. Add devices from Discover
to monitor them here.</p>
<table><thead><tr><th>Device</th><th>Environment</th><th>Model</th>
<th>Operating system</th><th>Agent version</th>
<th>Last management update</th>
<th class="action">Action</th></tr></thead>
<tbody>{body}</tbody></table></main></html>"""


def add_device(site_slug: str, device_id: str, name: str):
    with psycopg.connect("", connect_timeout=5) as conn:
        site = conn.execute(
            "SELECT id FROM sites WHERE slug = %s", (site_slug,)
        ).fetchone()
        if site is None:
            raise SiteMissing
        conn.execute(
            """
            INSERT INTO devices (site_id, mobivisor_device_id, name, monitored)
            VALUES (%s, %s, %s, true)
            ON CONFLICT (mobivisor_device_id) DO UPDATE SET
                site_id = EXCLUDED.site_id,
                name = EXCLUDED.name,
                monitored = true
            """,
            (site[0], device_id, name),
        )


def remove_device(device_db_id: int):
    with psycopg.connect("", connect_timeout=5) as conn:
        conn.execute(
            "UPDATE devices SET monitored = false WHERE id = %s",
            (device_db_id,),
        )


def discover_devices(config: Config):
    if not (config.mobivisor_base_url and config.mobivisor_token):
        return None
    devices = list_mobivisor_devices(
        config.mobivisor_base_url,
        config.mobivisor_token,
        timeout=config.provider_timeout,
        verify_tls=not config.mobivisor_insecure_tls,
    )
    with psycopg.connect("", connect_timeout=5) as conn:
        mapped = {
            row[0]
            for row in conn.execute(
                "SELECT mobivisor_device_id FROM devices WHERE monitored = true"
            ).fetchall()
        }
    for device in devices:
        device["mapped"] = device.get("device_id") in mapped
    return devices


def create_app(
    lookup: DeviceProvider | None = None,
    config: Config | None = None,
    tenant_resolver: TenantResolver | None = None,
):
    config = config if config is not None else load_config()
    session_secret = config.session_secret
    if not session_secret or len(session_secret) < 32:
        raise ConfigError("HOMEPOT_SESSION_SECRET must be at least 32 characters")
    secret: str = session_secret
    configure_logging(config.log_dir, console=False)
    if lookup is None:
        if config.mobivisor_base_url and config.mobivisor_token:
            lookup = MobiVisorDeviceProvider(
                config.mobivisor_base_url,
                config.mobivisor_token,
                timeout=config.provider_timeout,
                verify_tls=not config.mobivisor_insecure_tls,
            )
        else:

            def demo_lookup(device_id: str) -> Inventory:
                return lookup_demo_device(device_id)

            lookup = demo_lookup

    def application(environ, start_response):
        path = environ["PATH_INFO"]
        method = environ["REQUEST_METHOD"]
        query = parse_qs(environ.get("QUERY_STRING", ""))
        secure = environ.get("wsgi.url_scheme") == "https"
        cookies = read_cookies(environ)
        raw_session = cookies.get(SESSION_COOKIE_NAME, "")
        resolver = (
            tenant_resolver
            if tenant_resolver is not None
            else EnvDefaultTenantResolver()
        )
        tenant_context = resolver.resolve(
            environ.get("HTTP_HOST", config.host),
            {key: value for key, value in environ.items() if key.startswith("HTTP_")},
            config,
        )
        resolved_site_slug = tenant_context.site_slug
        user_id = read_session(raw_session, secret)

        def html_response(status, body, response_cookies=None, extra_headers=None):
            headers = [
                ("Content-Type", "text/html; charset=utf-8"),
                ("Cache-Control", "no-store"),
            ]
            headers.extend(("Set-Cookie", value) for value in response_cookies or [])
            headers.extend(extra_headers or [])
            start_response(status, headers)
            return [body.encode("utf-8")]

        def login_problem(status, message):
            value = create_session(0, secret, LOGIN_CSRF_MAX_AGE)
            cookie = session_cookie_header(value, LOGIN_CSRF_MAX_AGE, secure)
            return html_response(
                status, render_login(csrf_token(value, secret), message), [cookie]
            )

        if path == "/login":
            if user_id:
                return redirect_response(start_response, DASHBOARD_PATH)
            if method == "GET":
                value = create_session(0, secret, LOGIN_CSRF_MAX_AGE)
                cookie = session_cookie_header(value, LOGIN_CSRF_MAX_AGE, secure)
                return html_response(
                    "200 OK", render_login(csrf_token(value, secret)), [cookie]
                )
            if method != "POST":
                return html_response(
                    "405 Method Not Allowed",
                    render_error("Use GET or POST"),
                    extra_headers=[("Allow", "GET, POST")],
                )
            try:
                form = read_form(environ)
            except BadRequest:
                return login_problem("400 Bad Request", "Bad request")
            supplied = form.get("csrf_token", [""])[0]
            if read_session(raw_session, secret) != 0 or not validate_csrf(
                supplied, secret, raw_session
            ):
                return login_problem("403 Forbidden", "Invalid login request")
            try:
                authenticated = authenticate(
                    form.get("email", [""])[0], form.get("password", [""])[0]
                )
            except psycopg.Error:
                logger.exception("Login database unavailable")
                return login_problem(
                    "503 Service Unavailable", "Login temporarily unavailable"
                )
            if authenticated is None:
                logger.warning("Failed operator login")
                return login_problem("401 Unauthorized", "Invalid email or password")
            value = create_session(authenticated, secret, config.session_max_age)
            cookie = session_cookie_header(value, config.session_max_age, secure)
            return redirect_response(start_response, DASHBOARD_PATH, [cookie])

        if path == "/logout":
            if method != "POST":
                return html_response(
                    "405 Method Not Allowed",
                    render_error("Use POST"),
                    extra_headers=[("Allow", "POST")],
                )
            if not user_id:
                return redirect_response(start_response, "/login")
            try:
                form = read_form(environ)
            except BadRequest:
                status, message = "400 Bad Request", "Bad request"
            else:
                if not validate_csrf(
                    form.get("csrf_token", [""])[0], secret, raw_session
                ):
                    status, message = "403 Forbidden", "Invalid CSRF token"
                else:
                    expired = session_cookie_header("", 0, secure)
                    return redirect_response(start_response, "/login", [expired])
            csrf = csrf_token(raw_session, secret)
            return html_response(status, render_error(message, csrf))

        if not user_id:
            if path.startswith("/api/"):
                headers = [
                    ("Content-Type", "application/json"),
                    ("Cache-Control", "no-store"),
                ]
                start_response("401 Unauthorized", headers)
                return [json.dumps({"error": "Log in required"}).encode()]
            return redirect_response(start_response, "/login")

        csrf = csrf_token(raw_session, secret)
        status = "200 OK"
        site_name = None
        observations = None
        message = ""
        api_history_name = named_path(path, "/api/devices", "/history")
        if api_history_name is None:
            api_history_name = named_path(path, "/api/terminals", "/history")
        api_device_name = named_path(path, "/api/devices")
        if api_device_name is None:
            api_device_name = named_path(path, "/api/terminals")
        api_collection = path.rstrip("/") in ("/api/devices", "/api/terminals")
        device_history_name = named_path(path, "/devices", "/history")
        legacy_device_name = named_path(path, "/terminals")
        if path == "/devices" and method == "POST":
            try:
                form = read_form(environ)
            except BadRequest:
                status, message = "400 Bad Request", "Bad request"
            else:
                if not validate_csrf(
                    form.get("csrf_token", [""])[0], secret, raw_session
                ):
                    status, message = "403 Forbidden", "Invalid CSRF token"
                else:
                    site_slug = form.get("site", [resolved_site_slug])[0]
                    device_id = form.get("device_id", [""])[0]
                    name = form.get("name", [device_id])[0]
                    try:
                        add_device(site_slug, device_id, name)
                    except SiteMissing:
                        status, message = "404 Not Found", "Site not found"
                    except psycopg.Error:
                        logger.exception("Database unavailable")
                        status, message = (
                            "503 Service Unavailable",
                            "Database unavailable",
                        )
                    else:
                        return redirect_response(start_response, "/discover")
        elif path == "/devices/remove" and method == "POST":
            try:
                form = read_form(environ)
                db_id = int(form.get("db_id", ["0"])[0])
            except (BadRequest, ValueError):
                status, message = "400 Bad Request", "Bad request"
            else:
                if not validate_csrf(
                    form.get("csrf_token", [""])[0], secret, raw_session
                ):
                    status, message = "403 Forbidden", "Invalid CSRF token"
                else:
                    try:
                        remove_device(db_id)
                    except psycopg.Error:
                        logger.exception("Database unavailable")
                        status, message = (
                            "503 Service Unavailable",
                            "Database unavailable",
                        )
                    else:
                        return redirect_response(start_response, DASHBOARD_PATH)
        elif method != "GET":
            status, message = "405 Method Not Allowed", "Use GET"
        elif api_history_name is not None:
            site_slug = query.get("site", [resolved_site_slug])[0]
            try:
                site_name, _, history = observe_history(
                    config, site_slug, api_history_name
                )
            except DeviceMissing:
                status, message = "404 Not Found", "Device not found"
            except psycopg.Error:
                logger.exception("Database unavailable")
                status, message = "503 Service Unavailable", "Database unavailable"
            else:
                observations = history
        elif api_collection or api_device_name is not None:
            site_slug = query.get("site", [resolved_site_slug])[0]
            try:
                site_name, observations = observe_site(
                    lookup, config, site_slug, api_device_name
                )
            except SiteMissing:
                status, message = "404 Not Found", "Site not found"
            except DeviceMissing:
                status, message = "404 Not Found", "Device not found"
            except InvalidResponse:
                logger.warning("Invalid provider response site=%s", site_slug)
                status, message = "502 Bad Gateway", "Invalid provider response"
            except ProviderUnavailable:
                logger.exception("Provider unavailable site=%s", site_slug)
                status, message = "503 Service Unavailable", "Provider unavailable"
            except psycopg.Error:
                logger.exception("Database unavailable")
                status, message = "503 Service Unavailable", "Database unavailable"
            else:
                if api_device_name is not None and not observations:
                    status, message = "404 Not Found", "Device not found"
                    observations = None
        elif path == "/api/discover":
            try:
                devices = discover_devices(config)
            except ProviderUnavailable:
                logger.exception("Provider unavailable")
                status, message = "503 Service Unavailable", "Provider unavailable"
            except psycopg.Error:
                logger.exception("Database unavailable")
                status, message = "503 Service Unavailable", "Database unavailable"
            except InvalidResponse:
                logger.warning("Invalid provider response")
                status, message = "502 Bad Gateway", "Invalid provider response"
            else:
                if devices is None:
                    status, message = (
                        "503 Service Unavailable",
                        "Live adapter not configured",
                    )
                else:
                    observations = devices
        elif path == "/discover":
            try:
                devices = discover_devices(config)
            except ProviderUnavailable:
                logger.exception("Provider unavailable")
                status, message = "503 Service Unavailable", "Provider unavailable"
            except psycopg.Error:
                logger.exception("Database unavailable")
                status, message = "503 Service Unavailable", "Database unavailable"
            except InvalidResponse:
                logger.warning("Invalid provider response")
                status, message = "502 Bad Gateway", "Invalid provider response"
            else:
                if devices is None:
                    status, message = (
                        "503 Service Unavailable",
                        "Live adapter not configured",
                    )
                else:
                    observations = devices
        elif device_history_name is not None:
            site_slug = query.get("site", [resolved_site_slug])[0]
            try:
                site_name, _, history = observe_history(
                    config, site_slug, device_history_name
                )
            except DeviceMissing:
                status, message = "404 Not Found", "Device not found"
            except psycopg.Error:
                logger.exception("Database unavailable")
                status, message = "503 Service Unavailable", "Database unavailable"
            else:
                observations = history
        elif legacy_device_name is not None:
            location = f"/devices/{quote(legacy_device_name, safe='')}/history"
            if query:
                location = f"{location}?{urlencode(query, doseq=True)}"
            return redirect_response(start_response, location)
        elif path == "/":
            return redirect_response(start_response, DASHBOARD_PATH)
        elif path == DASHBOARD_PATH:
            site_slug = resolved_site_slug
            try:
                site_name, observations = observe_site(lookup, config, site_slug)
            except SiteMissing:
                status, message = "404 Not Found", "Site not found"
            except DeviceMissing:
                status, message = "404 Not Found", "Device not found"
            except InvalidResponse:
                logger.warning("Invalid provider response site=%s", site_slug)
                status, message = "502 Bad Gateway", "Invalid provider response"
            except ProviderUnavailable:
                logger.exception("Provider unavailable site=%s", site_slug)
                status, message = "503 Service Unavailable", "Provider unavailable"
            except psycopg.Error:
                logger.exception("Database unavailable")
                status, message = "503 Service Unavailable", "Database unavailable"
        else:
            status, message = "404 Not Found", "Page not found"

        content_type = "text/plain; charset=utf-8"
        api_single_device = api_device_name is not None and api_history_name is None
        if path == "/api/discover" or api_history_name is not None:
            content_type = "application/json"
            body = json.dumps(
                observations if observations is not None else {"error": message},
                indent=2,
            )
        elif api_collection or api_single_device:
            content_type = "application/json"
            if api_single_device:
                body = json.dumps(
                    (
                        observations[0]
                        if observations
                        else {"error": "Device not found"}
                    ),
                    indent=2,
                )
            else:
                body = json.dumps(
                    observations if observations is not None else {"error": message},
                    indent=2,
                )
        elif path == "/discover":
            content_type = "text/html; charset=utf-8"
            body = (
                render_discovery(observations, resolved_site_slug, csrf)
                if observations is not None
                else render_error(message, csrf)
            )
        elif device_history_name is not None:
            content_type = "text/html; charset=utf-8"
            body = (
                render_device_history(
                    site_name or resolved_site_slug,
                    device_history_name,
                    observations,
                    csrf,
                )
                if observations is not None
                else render_error(message, csrf)
            )
        elif observations is not None:
            content_type = "text/html; charset=utf-8"
            body = render_site(
                site_name or resolved_site_slug, observations, resolved_site_slug, csrf
            )
        else:
            content_type = "text/html; charset=utf-8"
            body = render_error(message, csrf)
        logger.info("%s %s -> %s", method, path, status)
        headers = [("Content-Type", content_type), ("Cache-Control", "no-store")]
        if status.startswith("405"):
            headers.append(("Allow", "GET"))
        start_response(status, headers)
        return [body.encode("utf-8")]

    return application


if __name__ == "__main__":
    config = load_config()
    configure_logging(config.log_dir)
    logger.info(
        "Starting dashboard host=%s port=%s site=%s log_dir=%s",
        config.host,
        config.port,
        config.site_slug,
        config.log_dir,
    )
    with make_server(config.host, config.port, create_app(config=config)) as server:
        print(f"Dashboard: http://{config.host}:{config.port}")
        server.serve_forever()
