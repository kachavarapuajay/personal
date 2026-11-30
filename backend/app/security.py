"""Password hashing, JWT access tokens and role/permission mapping."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt

from .config import settings

_PBKDF2_ROUNDS = 240_000


# --------------------------------------------------------------- passwords

def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), _PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${_PBKDF2_ROUNDS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, rounds, salt, digest = stored.split("$")
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(rounds))
    return hmac.compare_digest(candidate.hex(), digest)


def new_token(nbytes: int = 24) -> str:
    return secrets.token_urlsafe(nbytes)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# --------------------------------------------------------------- JWT

def create_access_token(user_id: int, role: str, company_id: str | None) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "company_id": company_id,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
        "typ": "access",
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_refresh_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(days=settings.refresh_token_days),
        "typ": "refresh",
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])


# --------------------------------------------------------------- permissions

PERMISSIONS: dict[str, set[str]] = {
    "owner": {"*"},
    "manager": {
        "dashboard", "reports", "parties", "stock", "gst", "daybook", "ledger",
        "entries.create", "entries.view", "reminders", "visits", "visits.team",
        "followups", "team.view",
    },
    "salesperson": {
        "dashboard", "parties", "stock", "ledger", "entries.create", "entries.view",
        "visits", "followups", "reminders",
    },
    "auditor": {"dashboard", "reports", "parties", "stock", "gst", "daybook", "ledger"},
}


def permissions_for(role: str, overrides: dict | None = None) -> list[str]:
    base = set(PERMISSIONS.get(role, set()))
    if overrides:
        base |= set(overrides.get("allow", []) or [])
        base -= set(overrides.get("deny", []) or [])
    return sorted(base)


def has_permission(role: str, overrides: dict | None, permission: str) -> bool:
    perms = permissions_for(role, overrides)
    return "*" in perms or permission in perms
