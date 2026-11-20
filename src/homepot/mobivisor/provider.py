"""Synthetic provider and mapping for the read-only prototype."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


class DeviceMissing(Exception):
    """The provider could not find the configured terminal."""


class ProviderUnavailable(Exception):
    """The provider could not complete a lookup."""


class InvalidResponse(ValueError):
    """The provider returned an unexpected device payload."""


@dataclass(frozen=True)
class Inventory:
    operating_system: str | None
    agent_version: str | None
    source: str
    device_reported_at: datetime | None = None


class DeviceProvider(Protocol):
    """Look up a terminal and return validated, provider-independent inventory."""

    def __call__(self, device_id: str, /) -> Inventory:
        """Return inventory or raise a domain error from this module."""
        ...


def lookup_demo_device(
    device_id: str, *, expected_device_id: str = "demo-pos-1"
) -> Inventory:
    if device_id != expected_device_id:
        raise DeviceMissing
    return map_inventory(
        {
            "device_id": device_id,
            "operating_system": "Windows 11",
            "agent_version": "0.1.0",
        },
        device_id,
    )


def map_inventory(payload: object, device_id: str) -> Inventory:
    """Validate the synthetic contract at the provider boundary."""
    if not isinstance(payload, dict) or payload.get("device_id") != device_id:
        raise InvalidResponse
    os = payload.get("operating_system")
    version = payload.get("agent_version")
    if any(value is not None and not isinstance(value, str) for value in (os, version)):
        raise InvalidResponse
    return Inventory(os, version, source="mobivisor_stub")
