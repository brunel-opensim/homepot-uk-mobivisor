import unittest

from homepot.mobivisor.auth import (
    create_session,
    csrf_token,
    hash_password,
    read_session,
    validate_csrf,
    verify_password,
)


class PasswordHashTest(unittest.TestCase):
    def test_accepts_correct_password(self):
        encoded = hash_password("correct horse battery staple")
        self.assertTrue(verify_password("correct horse battery staple", encoded))

    def test_rejects_wrong_password(self):
        encoded = hash_password("correct horse battery staple")
        self.assertFalse(verify_password("wrong password", encoded))

    def test_uses_a_fresh_salt(self):
        first = hash_password("same password")
        second = hash_password("same password")
        self.assertNotEqual(first, second)
        self.assertTrue(verify_password("same password", first))
        self.assertTrue(verify_password("same password", second))

    def test_rejects_malformed_hashes(self):
        for encoded in ("", "not-a-hash", "pbkdf2_sha256$abc$def$ghi"):
            with self.subTest(encoded=encoded):
                self.assertFalse(verify_password("anything", encoded))


class SessionTest(unittest.TestCase):
    SECRET = "test-session-secret-with-at-least-thirty-two-chars"

    def test_signed_session_round_trip(self):
        cookie = create_session(42, self.SECRET, max_age=60)
        self.assertEqual(read_session(cookie, self.SECRET), 42)

    def test_tampered_and_expired_sessions_are_rejected(self):
        cookie = create_session(42, self.SECRET, max_age=60)
        tampered = cookie[:-1] + ("1" if cookie.endswith("0") else "0")
        self.assertIsNone(read_session(tampered, self.SECRET))
        expired = create_session(42, self.SECRET, max_age=-1)
        self.assertIsNone(read_session(expired, self.SECRET))

    def test_csrf_is_bound_to_the_session(self):
        cookie = create_session(42, self.SECRET, max_age=60)
        token = csrf_token(cookie, self.SECRET)
        self.assertTrue(validate_csrf(token, self.SECRET, cookie))
        self.assertFalse(
            validate_csrf(token, self.SECRET, create_session(43, self.SECRET))
        )


if __name__ == "__main__":
    unittest.main()
