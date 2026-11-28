"""Password hashing and JWT access tokens.

Configuration (environment variables):
  JWT_SECRET               HMAC key for signing tokens. The default below is for
                           local development only; set your own anywhere else.
  JWT_EXPIRE_MINUTES       Token lifetime in minutes (default 60).
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from pwdlib import PasswordHash

logger = logging.getLogger(__name__)

DEV_JWT_SECRET = "taskflow-local-development-secret-do-not-use-in-production"
JWT_SECRET = os.getenv("JWT_SECRET") or DEV_JWT_SECRET
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

if JWT_SECRET == DEV_JWT_SECRET:
    logger.warning("JWT_SECRET is not set; using the built-in development secret.")

# Argon2id with pwdlib's recommended parameters.
password_hasher = PasswordHash.recommended()
# Verified against when the email is unknown, so a failed login takes the same
# time whether or not the account exists.
_DUMMY_HASH = password_hasher.hash("taskflow-timing-dummy")


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        password_hasher.verify(password, _DUMMY_HASH)
        return False
    return password_hasher.verify(password, password_hash)


def create_access_token(
    user_id: int,
    role: str,
    expires_delta: timedelta | None = None,
    now: datetime | None = None,
) -> str:
    issued = now or datetime.now(timezone.utc)
    expires = issued + (expires_delta or timedelta(minutes=JWT_EXPIRE_MINUTES))
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "iat": int(issued.timestamp()),
        "exp": int(expires.timestamp()),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Return the claims, or raise jwt.InvalidTokenError (including expiry)."""
    return jwt.decode(
        token,
        JWT_SECRET,
        algorithms=[JWT_ALGORITHM],
        options={"require": ["sub", "exp"]},
    )
