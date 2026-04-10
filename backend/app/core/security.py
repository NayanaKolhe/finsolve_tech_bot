"""
Security utilities: password hashing (bcrypt) and JWT creation/verification.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
from jose import JWTError, jwt

from app.config import settings


# Password hashing (direct bcrypt — no passlib)
def hash_password(plain_password: str) -> str:
    """Return a bcrypt hash of *plain_password*."""
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Return True if *plain_password* matches *hashed_password*."""
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))



# JWT utilities
def create_access_token(
    subject: str,
    role: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """
    Create a signed JWT access token.

    Parameters
    ----------
    subject:
        The value to store as the ``sub`` claim (typically a username).
    role:
        The user's role; stored as a custom ``role`` claim.
    expires_delta:
        How long the token should be valid.  Defaults to
        ``settings.ACCESS_TOKEN_EXPIRE_MINUTES``.
    """
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    now = datetime.now(tz=timezone.utc)
    expire = now + expires_delta

    payload = {
        "sub": subject,
        "role": role,
        "iat": now,
        "exp": expire,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict:
    """
    Decode and verify a JWT access token.

    Returns the decoded payload dict.

    Raises
    ------
    jose.JWTError
        If the token is invalid, expired, or cannot be decoded.
    """
    return jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )


def extract_username_from_token(token: str) -> Optional[str]:
    """
    Convenience helper – returns the ``sub`` claim or *None* on failure.
    """
    try:
        payload = decode_access_token(token)
        return payload.get("sub")
    except JWTError:
        return None


def extract_role_from_token(token: str) -> Optional[str]:
    """
    Convenience helper – returns the ``role`` claim or *None* on failure.
    """
    try:
        payload = decode_access_token(token)
        return payload.get("role")
    except JWTError:
        return None
