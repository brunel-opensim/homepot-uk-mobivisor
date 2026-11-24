"""Local dashboard and API for one configured demo terminal."""

import json
import logging
from datetime import UTC, datetime
from html import escape
from wsgiref.simple_server import make_server

import psycopg

from .config import Config, load_config
from .logging_config import configure_logging
from .provider import (
    DeviceMissing,
    DeviceProvider,
    InvalidResponse,
    Inventory,
    MobiVisorDeviceProvider,
    ProviderUnavailable,
    lookup_demo_device,
)

logger = logging.getLogger("homepot.mobivisor.app")


def observe_terminal(lookup: DeviceProvider, config: Config):
    logger.debug(
        "Resolving terminal site=%s device=%s",
        config.site_slug,
        config.provider_device_id,
    )
    with psycopg.connect("", connect_timeout=5) as conn:
        terminal = conn.execute(
            """
            SELECT devices.id, devices.name, sites.name, devices.mobivisor_device_id
            FROM devices JOIN sites ON sites.id = devices.site_id
            WHERE sites.slug = %s AND devices.mobivisor_device_id = %s
            """,
            (config.site_slug, config.provider_device_id),
        ).fetchone()
        if terminal is None:
            logger.warning(
                "Terminal not found site=%s device=%s",
                config.site_slug,
                config.provider_device_id,
            )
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
    logger.info(
        "Observation recorded terminal=%s site=%s source=%s observed_at=%s "
        "device_reported_at=%s",
        terminal_name,
        site_name,
        inventory.source,
        fetched_at.isoformat(),
        (
            inventory.device_reported_at.isoformat()
            if inventory.device_reported_at is not None
            else "unknown"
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
    source_labels = {
        "mobivisor_stub": "Synthetic MobiVisor data",
        "mobivisor": "MobiVisor data",
    }
    source_label = escape(source_labels.get(source, source))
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


def create_app(lookup: DeviceProvider | None = None, config: Config | None = None):
    config = config if config is not None else load_config()
    configure_logging(config.log_dir, console=False)
    if lookup is None:
        if config.mobivisor_base_url and config.mobivisor_token:
            lookup = MobiVisorDeviceProvider(
                config.mobivisor_base_url,
                config.mobivisor_token,
                timeout=config.provider_timeout,
            )
        else:

            def demo_lookup(device_id: str) -> Inventory:
                return lookup_demo_device(
                    device_id, expected_device_id=config.provider_device_id
                )

            lookup = demo_lookup

    def application(environ, start_response):
        path = environ["PATH_INFO"]
        method = environ["REQUEST_METHOD"]
        status = "200 OK"
        observation = None
        if path not in ("/", "/api/terminal"):
            status, message = "404 Not Found", "Page not found"
        elif method != "GET":
            status, message = "405 Method Not Allowed", "Use GET"
        else:
            try:
                observation = observe_terminal(lookup, config)
            except DeviceMissing:
                status, message = "404 Not Found", "Terminal not found"
            except InvalidResponse:
                logger.warning(
                    "Invalid provider response site=%s device=%s",
                    config.site_slug,
                    config.provider_device_id,
                )
                status, message = "502 Bad Gateway", "Invalid provider response"
            except ProviderUnavailable:
                logger.exception(
                    "Provider unavailable site=%s device=%s",
                    config.site_slug,
                    config.provider_device_id,
                )
                status, message = "503 Service Unavailable", "Provider unavailable"
            except psycopg.Error:
                logger.exception("Database unavailable")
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
        "Starting dashboard host=%s port=%s site=%s device=%s log_dir=%s",
        config.host,
        config.port,
        config.site_slug,
        config.provider_device_id,
        config.log_dir,
    )
    with make_server(config.host, config.port, create_app(config=config)) as server:
        print(f"Dashboard: http://{config.host}:{config.port}")
        server.serve_forever()
