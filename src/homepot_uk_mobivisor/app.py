"""Local dashboard and API for one configured demo terminal."""

import json
from datetime import UTC, datetime
from html import escape
from wsgiref.simple_server import make_server

import psycopg

from .mobivisor import (
    DeviceMissing,
    DeviceProvider,
    InvalidResponse,
    ProviderUnavailable,
    lookup_demo_device,
)

SITE_SLUG = "demo-restaurant"
PROVIDER_DEVICE_ID = "demo-pos-1"


def observe_terminal(lookup: DeviceProvider):
    with psycopg.connect("", connect_timeout=5) as conn:
        terminal = conn.execute(
            """
            SELECT devices.id, devices.name, sites.name, devices.mobivisor_device_id
            FROM devices JOIN sites ON sites.id = devices.site_id
            WHERE sites.slug = %s AND devices.mobivisor_device_id = %s
            """,
            (SITE_SLUG, PROVIDER_DEVICE_ID),
        ).fetchone()
        if terminal is None:
            raise DeviceMissing
        device_id, terminal_name, site_name, provider_id = terminal
        inventory = lookup(provider_id)
        fetched_at = datetime.now(UTC)
        conn.execute(
            """
            INSERT INTO device_observations
                (device_id, source, observed_at, device_reported_at,
                 operating_system, agent_version)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                device_id,
                inventory.source,
                fetched_at,
                inventory.device_reported_at,
                inventory.operating_system,
                inventory.agent_version,
            ),
        )
    return {
        "terminal": terminal_name,
        "site": site_name,
        "operating_system": inventory.operating_system,
        "agent_version": inventory.agent_version,
        "source": inventory.source,
        "observed_at": fetched_at.isoformat(),
        "device_reported_at": (
            inventory.device_reported_at.isoformat()
            if inventory.device_reported_at is not None
            else None
        ),
    }


def render_dashboard(observation):
    terminal = escape(observation["terminal"])
    site = escape(observation["site"])
    os = escape(observation["operating_system"] or "Unknown")
    version = escape(observation["agent_version"] or "Unknown")
    fetched_at = escape(observation["observed_at"])
    reported_at = escape(observation["device_reported_at"] or "Unknown")
    source = observation["source"]
    source_label = escape(
        "Synthetic MobiVisor data" if source == "mobivisor_stub" else source
    )
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{terminal} | HOMEPOT UK</title>
<style>
body {{ margin: 3rem auto; padding: 0 1rem; max-width: 38rem;
        font: 1rem/1.6 system-ui, sans-serif; color: #15283a; background: #f5f8fb; }}
main {{ padding: 1.5rem; border: 1px solid #cbd5e1; border-radius: 12px;
        background: white; }}
dt {{ font-weight: 600; }} dd {{ margin: 0 0 .8rem; }}
</style>
<main><p>{site}</p><h1>{terminal}</h1>
<dl><dt>Operating system</dt><dd>{os}</dd>
<dt>Agent version</dt><dd>{version}</dd>
<dt>Last check-in</dt><dd>{reported_at}</dd>
<dt>Lookup time (UTC)</dt><dd><time datetime="{fetched_at}">{fetched_at}</time></dd>
<dt>Source</dt><dd>{source_label}</dd></dl></main></html>"""


def create_app(lookup: DeviceProvider = lookup_demo_device):
    def application(environ, start_response):
        path = environ["PATH_INFO"]
        status = "200 OK"
        observation = None
        if path not in ("/", "/api/terminal"):
            status, message = "404 Not Found", "Page not found"
        elif environ["REQUEST_METHOD"] != "GET":
            status, message = "405 Method Not Allowed", "Use GET"
        else:
            try:
                observation = observe_terminal(lookup)
            except DeviceMissing:
                status, message = "404 Not Found", "Terminal not found"
            except InvalidResponse:
                status, message = "502 Bad Gateway", "Invalid provider response"
            except ProviderUnavailable:
                status, message = "503 Service Unavailable", "Provider unavailable"
            except psycopg.Error:
                status, message = "503 Service Unavailable", "Database unavailable"

        content_type = "text/plain; charset=utf-8"
        if path == "/api/terminal":
            content_type = "application/json"
            data = observation if observation is not None else {"error": message}
            body = json.dumps(data)
        elif observation is not None:
            content_type = "text/html; charset=utf-8"
            body = render_dashboard(observation)
        else:
            body = message
        headers = [("Content-Type", content_type), ("Cache-Control", "no-store")]
        if status.startswith("405"):
            headers.append(("Allow", "GET"))
        start_response(status, headers)
        return [body.encode("utf-8")]

    return application


if __name__ == "__main__":
    with make_server("127.0.0.1", 8000, create_app()) as server:
        print("Dashboard: http://127.0.0.1:8000")
        server.serve_forever()
