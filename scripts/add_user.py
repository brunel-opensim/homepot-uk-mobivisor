#!/usr/bin/env python3
"""Add or update a local operator login without storing a plain password."""

from __future__ import annotations

import argparse
import getpass
import re
import sys

import psycopg

from homepot.mobivisor.auth import hash_password

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email", nargs="?", help="Operator email address")
    parser.add_argument(
        "--update",
        action="store_true",
        help="Replace the password hash for an existing email",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    email = (args.email or input("Email: ")).strip().lower()
    if not EMAIL_PATTERN.match(email):
        print("Enter a valid email address.", file=sys.stderr)
        return 2

    password = getpass.getpass("Password: ")
    if not password:
        print("Password must not be empty.", file=sys.stderr)
        return 2

    password_hash = hash_password(password)
    with psycopg.connect("", connect_timeout=5) as conn:
        existing = conn.execute(
            "SELECT 1 FROM users WHERE email = %s", (email,)
        ).fetchone()
        if existing and not args.update:
            print(
                "That email already exists; use --update to change it.", file=sys.stderr
            )
            return 1
        if existing:
            conn.execute(
                "UPDATE users SET password_hash = %s WHERE email = %s",
                (password_hash, email),
            )
            action = "updated"
        else:
            conn.execute(
                "INSERT INTO users (email, password_hash) VALUES (%s, %s)",
                (email, password_hash),
            )
            action = "added"

    print(f"User {action} for {email}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
