"""
assistant/auth.py

Verifies session credentials against the account record.

Requirement §1 / §1.1: only a visitor who presents a valid, unexpired session
token (OAuth 2.0 bearer token or signed session cookie) is considered to have
proved their identity.  Possession of an account ID or email address alone is
NOT sufficient.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from typing import Optional


# ---------------------------------------------------------------------------
# Secret key used to sign / verify session tokens.
# Set the SESSION_SECRET environment variable in production.
# ---------------------------------------------------------------------------
_SECRET: bytes = os.environ.get("SESSION_SECRET", "change-me-in-production").encode()

# Token format (pipe-separated, then HMAC appended with a dot):
#   "<account_id>|<expires_at_unix_ts>.<hex_hmac>"
_SEP = "|"
_SIG_SEP = "."


def _sign(payload: str) -> str:
    """Return payload + '.' + HMAC-SHA256 hex digest."""
    sig = hmac.new(_SECRET, payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}{_SIG_SEP}{sig}"


def _verify(token: str) -> Optional[str]:
    """
    Verify the token signature and expiry.

    Returns the raw payload string on success, None on any failure.
    """
    if not token or _SIG_SEP not in token:
        return None

    # Split off the last segment as the signature
    last_dot = token.rfind(_SIG_SEP)
    payload = token[:last_dot]
    provided_sig = token[last_dot + 1:]

    expected_sig = hmac.new(_SECRET, payload.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_sig, provided_sig):
        return None

    return payload


def verify_session(token: str) -> Optional[str]:
    """
    Validate a session token and return the account_id it represents.

    Returns:
        account_id (str) if the token is valid and unexpired.
        None if the token is missing, malformed, tampered-with, or expired.
    """
    if not token:
        return None

    payload = _verify(token)
    if payload is None:
        return None

    # Expected payload: "<account_id>|<expires_at>"
    parts = payload.split(_SEP, 1)
    if len(parts) != 2:
        return None

    account_id, expires_str = parts
    try:
        expires_at = float(expires_str)
    except ValueError:
        return None

    if time.time() > expires_at:
        return None  # token has expired

    if not account_id:
        return None

    return account_id


def create_session_token(account_id: str, ttl_seconds: int = 3600) -> str:
    """
    Create a signed session token for the given account.

    This is a helper for tests and the authentication back-end;
    production systems would use their own token-issuance flow.
    """
    expires_at = int(time.time()) + ttl_seconds
    payload = f"{account_id}{_SEP}{expires_at}"
    return _sign(payload)


def get_account_id(session: dict) -> Optional[str]:
    """
    Convenience wrapper used throughout the agent layer.

    Accepts a request-scoped session dict that may carry a pre-verified
    account_id (cached from an earlier call to verify_session in the same
    request) or a raw token to verify on first access.

    Returns the verified account_id, or None.
    """
    # Prefer a pre-verified value cached on the session dict
    if "account_id" in session:
        return session["account_id"] or None

    token = session.get("token", "")
    account_id = verify_session(token)
    session["account_id"] = account_id  # cache for the lifetime of the request
    return account_id
