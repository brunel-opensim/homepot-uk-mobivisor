"""Runtime settings for the local dashboard and integration API."""

import base64
import json
import os
from dataclasses import dataclass
from pathlib import Path


class ConfigError(ValueError):
    """An environment setting has an invalid value."""


@dataclass(frozen=True)
class Config:
    """Selects the site to display and the local HTTP listener."""

    site_slug: str = "demo-restaurant"
    host: str = "127.0.0.1"
    port: int = 8000
    log_dir: Path = Path("logs")
    mobivisor_base_url: str | None = None
    mobivisor_token: str | None = None
    mobivisor_insecure_tls: bool = False
    provider_timeout: float = 10.0
    session_secret: str | None = None
    session_max_age: int = 8 * 60 * 60


def _env_int(name: str, default: str) -> int:
    raw = os.environ.get(name, default)
    try:
        return int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer") from exc


def _env_float(name: str, default: str) -> float:
    raw = os.environ.get(name, default)
    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number") from exc


def _env_bool(name: str, default: str = "false") -> bool:
    raw = os.environ.get(name, default).strip().lower()
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off", ""}:
        return False
    raise ConfigError(f"{name} must be a boolean")


def _decode_service_token(
    raw_token: str | None, base_url: str | None
) -> tuple[str | None, str | None]:
    """Accept either a raw JWT or a Base64-encoded MobiVisor service token."""
    if not raw_token:
        return base_url, raw_token
    try:
        decoded = base64.b64decode(raw_token, validate=True)
        payload = json.loads(decoded.decode("utf-8"))
    except (ValueError, json.JSONDecodeError, UnicodeDecodeError):
        return base_url, raw_token
    if not isinstance(payload, dict):
        return base_url, raw_token
    token = payload.get("token")
    url = payload.get("url")
    if not isinstance(token, str) or not token:
        return base_url, raw_token
    if isinstance(url, str) and url and not base_url:
        base_url = url
    return base_url, token


def load_config() -> Config:
    """Read settings from the environment, defaulting to the seeded demo values."""
    port = _env_int("HOMEPOT_PORT", "8000")
    if not 1 <= port <= 65535:
        raise ConfigError("HOMEPOT_PORT must be between 1 and 65535")
    timeout = _env_float("HOMEPOT_PROVIDER_TIMEOUT", "10")
    if timeout <= 0:
        raise ConfigError("HOMEPOT_PROVIDER_TIMEOUT must be positive")
    session_max_age = _env_int("HOMEPOT_SESSION_MAX_AGE", str(8 * 60 * 60))
    if session_max_age <= 0:
        raise ConfigError("HOMEPOT_SESSION_MAX_AGE must be positive")
    session_secret = os.environ.get("HOMEPOT_SESSION_SECRET")
    if not session_secret or len(session_secret) < 32:
        raise ConfigError(
            "HOMEPOT_SESSION_SECRET must be set to at least 32 characters"
        )
    base_url = os.environ.get("HOMEPOT_MOBIVISOR_BASE_URL")
    token = os.environ.get("HOMEPOT_MOBIVISOR_TOKEN")
    base_url, token = _decode_service_token(token, base_url)
    return Config(
        site_slug=os.environ.get("HOMEPOT_SITE_SLUG", "demo-restaurant"),
        host=os.environ.get("HOMEPOT_HOST", "127.0.0.1"),
        port=port,
        log_dir=Path(os.environ.get("HOMEPOT_LOG_DIR", "logs")),
        mobivisor_base_url=base_url,
        mobivisor_token=token,
        mobivisor_insecure_tls=_env_bool("HOMEPOT_MOBIVISOR_INSECURE_TLS"),
        provider_timeout=timeout,
        session_secret=session_secret,
        session_max_age=session_max_age,
    )
