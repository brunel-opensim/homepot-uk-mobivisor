"""Tenant resolution helpers for the multi-tenant MobiVisor integration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .config import Config


@dataclass(frozen=True)
class TenantContext:
    """Resolved tenant information for one request."""

    tenant: str
    site_slug: str
    base_url: str | None
    token: str | None


class TenantResolver(Protocol):
    """Resolve tenant context from request metadata and configuration."""

    def resolve(
        self, host: str, headers: dict[str, str], config: Config
    ) -> TenantContext:
        """Return tenant context for the current request."""


class EnvDefaultTenantResolver:
    """Default resolver used for local development and single-tenant runs."""

    def resolve(
        self, host: str, headers: dict[str, str], config: Config
    ) -> TenantContext:
        tenant = config.site_slug
        return TenantContext(
            tenant=tenant,
            site_slug=config.site_slug,
            base_url=config.mobivisor_base_url,
            token=config.mobivisor_token,
        )
