"""Synthetic provider and mapping for the read-only prototype."""

from dataclasses import dataclass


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


def lookup_demo_device(device_id: str) -> dict[str, object]:
    if device_id != "demo-pos-1":
        raise DeviceMissing
    return {
        "device_id": device_id,
        "operating_system": "Windows 11",
        "agent_version": "0.1.0",
    }


def map_inventory(payload: object, device_id: str) -> Inventory:
    """Validate the synthetic contract at the provider boundary."""
    if not isinstance(payload, dict) or payload.get("device_id") != device_id:
        raise InvalidResponse
    os = payload.get("operating_system")
    version = payload.get("agent_version")
    if any(value is not None and not isinstance(value, str) for value in (os, version)):
        raise InvalidResponse
    return Inventory(os, version)
