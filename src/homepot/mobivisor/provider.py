"""Synthetic and live MobiVisor providers for the read-only prototype."""

from __future__ import annotations

import json
import os
import ssl
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class DeviceMissing(Exception):
    """The provider could not find the configured device."""


class ProviderUnavailable(Exception):
    """The provider could not complete a lookup."""


class InvalidResponse(ValueError):
    """The provider returned an unexpected device payload."""


class ProviderHTTPError(Exception):
    """An HTTP response with a non-success status from the provider."""

    def __init__(self, status_code: int) -> None:
        super().__init__(f"provider returned HTTP {status_code}")
        self.status_code = status_code


@dataclass(frozen=True)
class Inventory:
    operating_system: str | None
    agent_version: str | None
    source: str
    device_reported_at: datetime | None = None
    last_management_update: datetime | None = None
    environment: str | None = None
    model: str | None = None


class DeviceProvider(Protocol):
    """Look up a device and return validated, provider-independent inventory."""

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
    environment = payload.get("environment")
    model = payload.get("model")
    if any(
        value is not None and not isinstance(value, str)
        for value in (os, version, environment, model)
    ):
        raise InvalidResponse
    return Inventory(
        os,
        version,
        source="mobivisor_stub",
        environment=environment,
        model=model,
    )


Transport = Callable[[str, dict[str, str], float], tuple[int, bytes]]


def list_mobivisor_devices(
    base_url: str,
    token: str,
    *,
    timeout: float = 10.0,
    transport: Transport | None = None,
    verify_tls: bool = True,
) -> list[dict[str, object]]:
    """List devices from the MobiVisor management API.

    The response envelope is intentionally kept as a normalised list of
    dictionaries. Pagination and filtering are not handled here; the caller
    should treat this as a best-effort discovery helper.
    """
    if transport is None:
        if verify_tls:
            transport = _default_transport
        else:
            transport = _insecure_default_transport
    url = f"{base_url.rstrip('/')}/devices"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    try:
        status_code, body = transport(url, headers, timeout)
    except ProviderHTTPError as exc:
        if exc.status_code == 400:
            raise InvalidResponse(str(exc)) from exc
        raise ProviderUnavailable(str(exc)) from exc
    except (ProviderUnavailable, DeviceMissing, InvalidResponse):
        raise
    except Exception as exc:  # pragma: no cover - defensive
        raise ProviderUnavailable(str(exc)) from exc

    if status_code != 200:
        if status_code == 400:
            raise InvalidResponse("provider returned HTTP 400")
        raise ProviderUnavailable(f"provider returned HTTP {status_code}")

    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InvalidResponse(str(exc)) from exc

    if not isinstance(payload, list):
        raise InvalidResponse("device list is not an array")

    summaries: list[dict[str, object]] = []
    for item in payload:
        if not isinstance(item, dict):
            raise InvalidResponse
        device_id = item.get("_id")
        if not isinstance(device_id, str) or not device_id.strip():
            continue
        status = item.get("status")
        if status is not None and not isinstance(status, dict):
            raise InvalidResponse
        status = status or {}
        summaries.append(
            {
                "device_id": device_id,
                "name": (
                    item.get("displayName")
                    if isinstance(item.get("displayName"), str)
                    else (
                        item.get("userName")
                        if isinstance(item.get("userName"), str)
                        else None
                    )
                ),
                "user": (
                    item.get("userName")
                    if isinstance(item.get("userName"), str)
                    else None
                ),
                "environment": (
                    item.get("environment")
                    if isinstance(item.get("environment"), str)
                    else None
                ),
                "model": (
                    status.get("device_model")
                    if isinstance(status.get("device_model"), str)
                    else None
                ),
                "operating_system": (
                    status.get("kernel_version")
                    if isinstance(status.get("kernel_version"), str)
                    else None
                ),
                "last_management_update": (
                    item.get("updatedAt")
                    if isinstance(item.get("updatedAt"), str)
                    else None
                ),
            }
        )
    return summaries


def _ssl_context() -> ssl.SSLContext | None:
    try:
        import certifi  # type: ignore[import-not-found]

        return ssl.create_default_context(  # type: ignore[no-any-return]
            cafile=certifi.where()
        )
    except Exception:
        pass
    for candidate in (
        "/etc/ssl/cert.pem",
        "/etc/ssl/certs/ca-certificates.crt",
        "/etc/pki/tls/certs/ca-bundle.crt",
    ):
        if os.path.isfile(candidate):
            try:
                return ssl.create_default_context(cafile=candidate)
            except Exception:
                continue
    return None


def _insecure_default_transport(
    url: str, headers: dict[str, str], timeout: float
) -> tuple[int, bytes]:
    return _default_transport(url, headers, timeout, verify=False)


def _default_transport(
    url: str, headers: dict[str, str], timeout: float, *, verify: bool = True
) -> tuple[int, bytes]:
    request = Request(url, headers=headers)
    if verify:
        context = _ssl_context()
    else:
        context = ssl._create_unverified_context()
    try:
        with urlopen(request, timeout=timeout, context=context) as response:
            return response.getcode(), response.read()
    except HTTPError as exc:
        raise ProviderHTTPError(exc.code) from exc
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        raise ProviderUnavailable(str(exc)) from exc


class MobiVisorDeviceProvider:
    """HTTP adapter for Dealdio's MobiVisor management API.

    Only ``GET /devices/{deviceId}`` is used. Transport is injectable so the
    adapter can be tested without network access.
    """

    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        timeout: float = 10.0,
        transport: Transport | None = None,
        verify_tls: bool = True,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        if transport is not None:
            self._transport = transport
        elif verify_tls:
            self._transport = _default_transport
        else:
            self._transport = _insecure_default_transport

    def __call__(self, device_id: str) -> Inventory:
        url = f"{self.base_url}/devices/{quote(device_id, safe='')}"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
        }
        try:
            status_code, body = self._transport(url, headers, self.timeout)
        except ProviderHTTPError as exc:
            if exc.status_code == 404:
                raise DeviceMissing from exc
            if exc.status_code == 400:
                raise InvalidResponse(str(exc)) from exc
            raise ProviderUnavailable(str(exc)) from exc
        except (ProviderUnavailable, DeviceMissing, InvalidResponse):
            raise
        except Exception as exc:  # pragma: no cover - defensive
            raise ProviderUnavailable(str(exc)) from exc

        if status_code != 200:
            if status_code == 404:
                raise DeviceMissing
            if status_code == 400:
                raise InvalidResponse("provider returned HTTP 400")
            raise ProviderUnavailable(f"provider returned HTTP {status_code}")

        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise InvalidResponse(str(exc)) from exc

        if not isinstance(payload, dict) or payload.get("_id") != device_id:
            raise InvalidResponse

        status = payload.get("status")
        if status is not None and not isinstance(status, dict):
            raise InvalidResponse

        operating_system: str | None = None
        agent_version: str | None = None
        environment: str | None = None
        model: str | None = None
        raw_environment = payload.get("environment")
        if raw_environment is not None and not isinstance(raw_environment, str):
            raise InvalidResponse
        environment = raw_environment
        if isinstance(status, dict):
            os_value = status.get("kernel_version")
            version_value = status.get("bor_secure_version_name")
            model_value = status.get("device_model")
            if os_value is not None and not isinstance(os_value, str):
                raise InvalidResponse
            if version_value is not None and not isinstance(version_value, str):
                raise InvalidResponse
            if model_value is not None and not isinstance(model_value, str):
                raise InvalidResponse
            operating_system = os_value
            agent_version = version_value
            model = model_value

        last_management_update = None
        raw_updated_at = payload.get("updatedAt")
        if raw_updated_at is not None:
            if not isinstance(raw_updated_at, str):
                raise InvalidResponse
            try:
                last_management_update = datetime.fromisoformat(
                    raw_updated_at.replace("Z", "+00:00")
                )
            except ValueError as exc:
                raise InvalidResponse(str(exc)) from exc
            if last_management_update.tzinfo is None:
                raise InvalidResponse("updatedAt has no timezone offset")

        # updatedAt is the management API's last update time. Its meaning as a
        # device report time is not verified, so it is exposed separately and
        # is not mapped to device_reported_at.
        return Inventory(
            operating_system=operating_system,
            agent_version=agent_version,
            source="mobivisor",
            last_management_update=last_management_update,
            environment=environment,
            model=model,
        )
