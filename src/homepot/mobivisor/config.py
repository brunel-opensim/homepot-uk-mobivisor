"""Runtime settings for the local read-only prototype."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    """Selects the seeded demo terminal and the local HTTP listener."""

    site_slug: str
    provider_device_id: str
    host: str
    port: int
    log_dir: Path
    mobivisor_base_url: str | None = None
    mobivisor_token: str | None = None
    provider_timeout: float = 10.0


def load_config() -> Config:
    """Read settings from the environment, defaulting to the seeded demo values."""
    return Config(
        site_slug=os.environ.get("HOMEPOT_SITE_SLUG", "demo-restaurant"),
        provider_device_id=os.environ.get("HOMEPOT_PROVIDER_DEVICE_ID", "demo-pos-1"),
        host=os.environ.get("HOMEPOT_HOST", "127.0.0.1"),
        port=int(os.environ.get("HOMEPOT_PORT", "8000")),
        log_dir=Path(os.environ.get("HOMEPOT_LOG_DIR", "logs")),
        mobivisor_base_url=os.environ.get("HOMEPOT_MOBIVISOR_BASE_URL"),
        mobivisor_token=os.environ.get("HOMEPOT_MOBIVISOR_TOKEN"),
        provider_timeout=float(os.environ.get("HOMEPOT_PROVIDER_TIMEOUT", "10")),
    )
