import unittest

from homepot.mobivisor.auth import hash_password, verify_password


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


if __name__ == "__main__":
    unittest.main()
