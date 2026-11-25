"""Password hashing, lookup and signed-session helpers for operator login."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time

import psycopg

ITERATIONS = 600_000
PREFIX = "pbkdf2_sha256"
SESSION_MAX_AGE = 8 * 60 * 60


def _encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def hash_password(password: str) -> str:
    """Return a self-contained PBKDF2 hash with a fresh random salt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return f"{PREFIX}${ITERATIONS}${_encode(salt)}${_encode(digest)}"


def verify_password(password: str, encoded: str) -> bool:
    """Check a password against a stored hash without leaking timing clues."""
    try:
        algorithm, iterations_text, salt_text, digest_text = encoded.split("$")
        if algorithm != PREFIX:
            return False
        iterations = int(iterations_text)
        if iterations <= 0:
            return False
        salt = _decode(salt_text)
        expected = _decode(digest_text)
    except (ValueError, TypeError):
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def authenticate(email: str, password: str) -> int | None:
    """Return the user id for valid credentials, otherwise None."""
    normalised = email.strip().lower()
    with psycopg.connect("", connect_timeout=5) as conn:
        row = conn.execute(
            "SELECT id, password_hash FROM users WHERE email = %s",
            (normalised,),
        ).fetchone()
    if row is None or not verify_password(password, row[1]):
        return None
    with psycopg.connect("", connect_timeout=5) as conn:
        conn.execute("UPDATE users SET last_login_at = now() WHERE id = %s", (row[0],))
    return row[0]


def _sign(value: str, secret: str) -> str:
    return hmac.new(
        secret.encode("utf-8"), value.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def create_session(user_id: int, secret: str, max_age: int = SESSION_MAX_AGE) -> str:
    """Return an expiring, HMAC-signed session cookie value."""
    expires_at = int(time.time()) + max_age
    encoded = _encode(f"{user_id}:{expires_at}".encode("utf-8"))
    return f"{encoded}.{_sign(encoded, secret)}"


def read_session(cookie: str, secret: str) -> int | None:
    """Validate a session cookie and return its user id."""
    if "." not in cookie:
        return None
    encoded, signature = cookie.rsplit(".", 1)
    if not hmac.compare_digest(signature, _sign(encoded, secret)):
        return None
    try:
        payload = _decode(encoded).decode("utf-8")
        user_id_text, expires_text = payload.split(":", 1)
        user_id, expires_at = int(user_id_text), int(expires_text)
    except (ValueError, UnicodeDecodeError):
        return None
    if expires_at <= int(time.time()):
        return None
    return user_id


def csrf_token(session_cookie: str, secret: str) -> str:
    """Derive a CSRF token from the current signed session."""
    return _sign(session_cookie, secret)


def validate_csrf(token: str, secret: str, session_cookie: str) -> bool:
    """Check a form token against the signed session cookie that issued it."""
    return bool(token) and hmac.compare_digest(
        token, csrf_token(session_cookie, secret)
    )
