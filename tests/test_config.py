import os
import unittest
from unittest.mock import patch

from homepot.mobivisor.config import ConfigError, load_config

SESSION_SECRET = "test-session-secret-with-at-least-thirty-two-chars"
BASE_ENV = {"HOMEPOT_SESSION_SECRET": SESSION_SECRET}


class LoadConfigTest(unittest.TestCase):
    def test_defaults(self):
        with patch.dict(os.environ, BASE_ENV, clear=True):
            config = load_config()
        self.assertEqual(config.site_slug, "demo-restaurant")
        self.assertEqual(config.host, "127.0.0.1")
        self.assertEqual(config.port, 8000)
        self.assertEqual(config.provider_timeout, 10.0)
        self.assertEqual(config.session_secret, SESSION_SECRET)

    def test_valid_overrides(self):
        overrides = {
            **BASE_ENV,
            "HOMEPOT_SITE_SLUG": "another-restaurant",
            "HOMEPOT_PORT": "9000",
            "HOMEPOT_PROVIDER_TIMEOUT": "2.5",
            "HOMEPOT_SESSION_MAX_AGE": "3600",
        }
        with patch.dict(os.environ, overrides, clear=True):
            config = load_config()
        self.assertEqual(config.site_slug, "another-restaurant")
        self.assertEqual(config.port, 9000)
        self.assertEqual(config.provider_timeout, 2.5)
        self.assertEqual(config.session_max_age, 3600)

    def test_invalid_numeric_values_are_rejected(self):
        cases = (
            {"HOMEPOT_PORT": "not-a-port"},
            {"HOMEPOT_PORT": "70000"},
            {"HOMEPOT_PROVIDER_TIMEOUT": "soon"},
            {"HOMEPOT_PROVIDER_TIMEOUT": "0"},
            {"HOMEPOT_SESSION_MAX_AGE": "0"},
        )
        for overrides in cases:
            with self.subTest(overrides=overrides):
                with patch.dict(os.environ, {**BASE_ENV, **overrides}, clear=True):
                    with self.assertRaises(ConfigError):
                        load_config()

    def test_session_secret_is_required(self):
        for secret in (None, "too-short"):
            with self.subTest(secret=secret):
                env = {} if secret is None else {"HOMEPOT_SESSION_SECRET": secret}
                with patch.dict(os.environ, env, clear=True):
                    with self.assertRaises(ConfigError):
                        load_config()


if __name__ == "__main__":
    unittest.main()
