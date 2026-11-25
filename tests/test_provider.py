import json
import unittest
from pathlib import Path

from homepot.mobivisor.provider import (
    DeviceMissing,
    InvalidResponse,
    MobiVisorDeviceProvider,
    ProviderHTTPError,
    ProviderUnavailable,
    list_mobivisor_devices,
    map_inventory,
)


class MobiVisorProviderTest(unittest.TestCase):
    def _payload(self, **overrides):
        payload = {
            "_id": "demo-pos-1",
            "status": {
                "kernel_version": "10.0.26200",
                "bor_secure_version_name": "windows-mdm-0.1",
            },
        }
        payload.update(overrides)
        return payload

    def test_maps_confirmed_inventory(self):
        payload = self._payload()

        def transport(url, headers, timeout):
            self.assertEqual(url, "https://example.test/devices/demo-pos-1")
            self.assertEqual(headers["Authorization"], "Bearer secret")
            self.assertEqual(timeout, 3.0)
            return 200, json.dumps(payload).encode()

        provider = MobiVisorDeviceProvider(
            "https://example.test/", "secret", timeout=3.0, transport=transport
        )
        inventory = provider("demo-pos-1")
        self.assertEqual(inventory.operating_system, "10.0.26200")
        self.assertEqual(inventory.agent_version, "windows-mdm-0.1")
        self.assertEqual(inventory.source, "mobivisor")
        self.assertIsNone(inventory.device_reported_at)

    def test_encodes_device_id_as_single_path_segment(self):
        def transport(url, headers, timeout):
            self.assertEqual(url, "https://example.test/devices/a%2Fb%3Fc")
            return 200, json.dumps(self._payload(_id="a/b?c")).encode()

        provider = MobiVisorDeviceProvider(
            "https://example.test", "secret", transport=transport
        )
        inventory = provider("a/b?c")
        self.assertEqual(inventory.source, "mobivisor")

    def test_missing_device_maps_to_device_missing(self):
        def transport(url, headers, timeout):
            raise ProviderHTTPError(404)

        provider = MobiVisorDeviceProvider(
            "https://example.test", "secret", transport=transport
        )
        with self.assertRaises(DeviceMissing):
            provider("demo-pos-1")

    def test_http_404_status_maps_to_device_missing(self):
        def transport(url, headers, timeout):
            return 404, b"{}"

        provider = MobiVisorDeviceProvider(
            "https://example.test", "secret", transport=transport
        )
        with self.assertRaises(DeviceMissing):
            provider("demo-pos-1")

    def test_http_400_status_maps_to_invalid_response(self):
        def transport(url, headers, timeout):
            raise ProviderHTTPError(400)

        provider = MobiVisorDeviceProvider(
            "https://example.test", "secret", transport=transport
        )
        with self.assertRaises(InvalidResponse):
            provider("demo-pos-1")

    def test_unavailable_provider(self):
        def transport(url, headers, timeout):
            raise ProviderHTTPError(500)

        provider = MobiVisorDeviceProvider(
            "https://example.test", "secret", transport=transport
        )
        with self.assertRaises(ProviderUnavailable):
            provider("demo-pos-1")

    def test_transport_exception_maps_to_unavailable(self):
        def transport(url, headers, timeout):
            raise RuntimeError("network down")

        provider = MobiVisorDeviceProvider(
            "https://example.test", "secret", transport=transport
        )
        with self.assertRaises(ProviderUnavailable):
            provider("demo-pos-1")

    def test_invalid_json_maps_to_invalid_response(self):
        def transport(url, headers, timeout):
            return 200, b"not json"

        provider = MobiVisorDeviceProvider(
            "https://example.test", "secret", transport=transport
        )
        with self.assertRaises(InvalidResponse):
            provider("demo-pos-1")

    def test_mismatched_identity_maps_to_invalid_response(self):
        payload = self._payload(_id="other")

        def transport(url, headers, timeout):
            return 200, json.dumps(payload).encode()

        provider = MobiVisorDeviceProvider(
            "https://example.test", "secret", transport=transport
        )
        with self.assertRaises(InvalidResponse):
            provider("demo-pos-1")

    def test_wrong_field_types_map_to_invalid_response(self):
        payload = self._payload(status={"kernel_version": 42})

        def transport(url, headers, timeout):
            return 200, json.dumps(payload).encode()

        provider = MobiVisorDeviceProvider(
            "https://example.test", "secret", transport=transport
        )
        with self.assertRaises(InvalidResponse):
            provider("demo-pos-1")

    def test_sanitised_fixture_maps_inventory(self):
        fixture_path = (
            Path(__file__).resolve().parent / "fixtures" / "mobivisor_device.json"
        )
        payload = json.loads(fixture_path.read_text())

        def transport(url, headers, timeout):
            return 200, json.dumps(payload).encode()

        provider = MobiVisorDeviceProvider(
            "https://example.test", "secret", transport=transport
        )
        inventory = provider("management-device-id")
        self.assertEqual(inventory.operating_system, "10.0.0.0")
        self.assertEqual(inventory.agent_version, "windows-mdm-0.1")
        self.assertEqual(inventory.environment, "Windows")
        self.assertEqual(inventory.model, "Redacted model")
        self.assertEqual(inventory.source, "mobivisor")
        self.assertIsNone(inventory.device_reported_at)
        self.assertIsNotNone(inventory.last_management_update)

    def test_missing_status_fields_are_allowed(self):
        payload = {"_id": "demo-pos-1"}

        def transport(url, headers, timeout):
            return 200, json.dumps(payload).encode()

        provider = MobiVisorDeviceProvider(
            "https://example.test", "secret", transport=transport
        )
        inventory = provider("demo-pos-1")
        self.assertIsNone(inventory.operating_system)
        self.assertIsNone(inventory.agent_version)

    def test_naive_updated_at_maps_to_invalid_response(self):
        payload = self._payload(updatedAt="2026-01-01T00:00:00")

        def transport(url, headers, timeout):
            return 200, json.dumps(payload).encode()

        provider = MobiVisorDeviceProvider(
            "https://example.test", "secret", transport=transport
        )
        with self.assertRaises(InvalidResponse):
            provider("demo-pos-1")

    def test_discovery_http_400_maps_to_invalid_response(self):
        def transport(url, headers, timeout):
            self.assertEqual(url, "https://example.test/devices")
            raise ProviderHTTPError(400)

        with self.assertRaises(InvalidResponse):
            list_mobivisor_devices(
                "https://example.test", "secret", transport=transport
            )

    def test_discovery_skips_devices_without_an_id(self):
        payload = [
            {"_id": "keep-me", "displayName": "Keep"},
            {"displayName": "No identifier"},
            {"_id": "   ", "displayName": "Blank identifier"},
        ]

        def transport(url, headers, timeout):
            return 200, json.dumps(payload).encode()

        devices = list_mobivisor_devices(
            "https://example.test", "secret", transport=transport
        )
        self.assertEqual([item["device_id"] for item in devices], ["keep-me"])


class ProviderMappingTest(unittest.TestCase):
    def test_map_inventory(self):
        inventory = map_inventory(
            {
                "device_id": "demo-pos-1",
                "operating_system": "Windows 11",
                "agent_version": "0.1.0",
            },
            "demo-pos-1",
        )
        self.assertEqual(inventory.source, "mobivisor_stub")


if __name__ == "__main__":
    unittest.main()
