"""Password hashing, access tokens and refresh tokens."""

import hashlib
import secrets
from datetime import timedelta

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

from app.db.base import utcnow

ALGORITHM = "HS256"

_password_hash = PasswordHash.recommended()  # Argon2id
# Verified when the email is unknown, so both failures take about the same time.
DUMMY_HASH = _password_hash.hash("not-a-real-password")


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hash.verify(password, password_hash)
    except UnknownHashError:  # for example the seeded users, who cannot log in
        return False


def create_access_token(user_id: int, role: str, secret: str, lifetime: timedelta) -> str:
    now = utcnow()
    claims = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + lifetime,
    }
    return jwt.encode(claims, secret, algorithm=ALGORITHM)


def read_access_token(token: str, secret: str) -> int | None:
    """Return the user id, or None if the token is invalid, expired or of the wrong type."""
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp", "iat", "type"]},
        )
        if claims["type"] != "access":
            return None
        return int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None


def new_refresh_token() -> str:
    """A long random string. It carries no data; the database says what it is for."""
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    # A plain fast hash is enough here: the token is random, unlike a password.
    return hashlib.sha256(token.encode()).hexdigest()
