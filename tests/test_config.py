import os
import unittest
from unittest.mock import patch

from homepot.mobivisor.config import ConfigError, load_config


class LoadConfigTest(unittest.TestCase):
    def test_defaults(self):
        with patch.dict(os.environ, {}, clear=True):
            config = load_config()
        self.assertEqual(config.site_slug, "demo-restaurant")
        self.assertEqual(config.host, "127.0.0.1")
        self.assertEqual(config.port, 8000)
        self.assertEqual(config.provider_timeout, 10.0)

    def test_valid_overrides(self):
        overrides = {
            "HOMEPOT_SITE_SLUG": "another-restaurant",
            "HOMEPOT_PORT": "9000",
            "HOMEPOT_PROVIDER_TIMEOUT": "2.5",
        }
        with patch.dict(os.environ, overrides, clear=True):
            config = load_config()
        self.assertEqual(config.site_slug, "another-restaurant")
        self.assertEqual(config.port, 9000)
        self.assertEqual(config.provider_timeout, 2.5)

    def test_invalid_numeric_values_are_rejected(self):
        cases = (
            {"HOMEPOT_PORT": "not-a-port"},
            {"HOMEPOT_PORT": "70000"},
            {"HOMEPOT_PROVIDER_TIMEOUT": "soon"},
            {"HOMEPOT_PROVIDER_TIMEOUT": "0"},
        )
        for overrides in cases:
            with self.subTest(overrides=overrides):
                with patch.dict(os.environ, overrides, clear=True):
                    with self.assertRaises(ConfigError):
                        load_config()


if __name__ == "__main__":
    unittest.main()
