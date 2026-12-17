"""CLI utility to reset or create an administrator user in Redis.

Usage inside the API container or local environment:
    python -m backend.reset_admin --user wisrovi --password <new_password>
"""

import argparse
import getpass
import sys

from backend.auth import AUTH_USERS_KEY, hash_password
from backend.config import settings
from backend.redis_client import get_redis_client


def reset_admin_credentials(username: str, password: str) -> bool:
    """Upserts a salted SHA-256 user credential into Redis.

    Args:
        username: Operator username to create or update.
        password: New plain-text password (minimum 6 characters).

    Returns:
        bool: True if stored successfully in Redis.
    """
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters long.")
    client = get_redis_client()
    hashed = hash_password(password)
    client.hset(AUTH_USERS_KEY, username, hashed)
    return True


def main(argv=None) -> int:
    """CLI entrypoint for resetting cluster control admin credentials."""
    parser = argparse.ArgumentParser(description="Reset NeuralForge Cluster Control admin credentials in Redis.")
    parser.add_argument("--user", default=settings.DEFAULT_ADMIN_USER, help="Admin username to update.")
    parser.add_argument("--password", default=None, help="New password (omit to prompt securely).")
    args = parser.parse_args(argv)

    password = args.password
    if not password:
        password = getpass.getpass(f"New password for '{args.user}': ")
        confirm = getpass.getpass("Confirm new password: ")
        if password != confirm:
            print("Error: Passwords do not match.", file=sys.stderr)
            return 1

    try:
        reset_admin_credentials(args.user, password)
        print(f"[OK] Credentials updated in Redis for operator '{args.user}'.")
        return 0
    except Exception as exc:
        print(f"[ERROR] Could not update credentials: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
