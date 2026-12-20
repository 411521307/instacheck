"""Shared-password login and signed, short-lived bearer tokens."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

from fastapi import HTTPException, Request

from app.config import settings
from app.usage_limits import consume

_COSTLY_POSTS = {"/api/check", "/api/investigate", "/api/scam-check", "/api/smart-check"}


def access_control_enabled() -> bool:
    return bool(settings.app_access_password and settings.app_auth_signing_secret)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def issue_token() -> tuple[str, int]:
    ttl = settings.auth_token_ttl_seconds
    payload = _b64(json.dumps({"sub": "shared-access", "exp": int(time.time()) + ttl}, separators=(",", ":")).encode())
    signature = hmac.new(settings.app_auth_signing_secret.encode(), payload.encode(), hashlib.sha256).digest()
    return f"{payload}.{_b64(signature)}", ttl


def validate_token(token: str) -> dict:
    try:
        payload, supplied_signature = token.split(".", 1)
        expected = _b64(hmac.new(settings.app_auth_signing_secret.encode(), payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(supplied_signature, expected):
            raise ValueError("signature")
        data = json.loads(_unb64(payload))
        if not isinstance(data, dict) or int(data.get("exp", 0)) <= int(time.time()):
            raise ValueError("expired")
        return data
    except (ValueError, TypeError, KeyError, json.JSONDecodeError, base64.binascii.Error):
        raise HTTPException(status_code=401, detail="Sign in again to continue.") from None


def login(password: str, request: Request) -> tuple[str, int]:
    if not access_control_enabled():
        raise HTTPException(status_code=503, detail="Hosted access control is not enabled.")
    ip = request.client.host if request.client else "unknown"
    allowed, retry = consume(f"login:{ip}", settings.auth_login_attempts, settings.auth_login_window_seconds)
    if not allowed:
        raise HTTPException(status_code=429, detail="Too many sign-in attempts. Try again later.", headers={"Retry-After": str(retry)})
    if not hmac.compare_digest(password.encode(), settings.app_access_password.encode()):
        raise HTTPException(status_code=401, detail="That password did not match.")
    return issue_token()


def require_access(request: Request) -> dict | None:
    if not access_control_enabled():
        return None
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="Sign in to use this checker.")
    claims = validate_token(token)
    # The password is shared, so limits must also be shared. Keying by bearer
    # token would let one person sign in repeatedly to multiply the quota.
    account_scope = str(claims.get("sub", "shared-access"))
    allowed, retry = consume(f"request:{account_scope}", settings.auth_requests_per_minute, 60)
    if not allowed:
        raise HTTPException(status_code=429, detail="Request limit reached for this minute. Try again shortly.", headers={"Retry-After": str(retry)})
    if request.method == "POST" and request.url.path in _COSTLY_POSTS:
        allowed, retry = consume(f"check:{account_scope}", settings.auth_checks_per_hour, 3600)
        if not allowed:
            raise HTTPException(status_code=429, detail="Check limit reached for this hour. Try again later.", headers={"Retry-After": str(retry)})
    return claims
