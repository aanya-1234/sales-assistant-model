"""
tests/test_auth.py

Tests for assistant/auth.py

Requirement §1 / §1.1:
  - Valid, unexpired token → returns account_id
  - Expired token → returns None
  - Tampered token → returns None
  - Missing / empty token → returns None
  - Account ID or email alone (no token) → returns None
"""

import time
import pytest
from assistant.auth import verify_session, create_session_token, get_account_id


def test_valid_token_returns_account_id():
    token = create_session_token("acct-001")
    assert verify_session(token) == "acct-001"


def test_expired_token_returns_none():
    # TTL of -1 means already expired
    token = create_session_token("acct-001", ttl_seconds=-1)
    assert verify_session(token) is None


def test_tampered_token_returns_none():
    token = create_session_token("acct-001")
    # Flip the last character to break the HMAC
    tampered = token[:-1] + ("x" if token[-1] != "x" else "y")
    assert verify_session(tampered) is None


def test_empty_token_returns_none():
    assert verify_session("") is None


def test_none_token_returns_none():
    assert verify_session(None) is None


def test_bare_account_id_is_not_a_valid_token():
    # Possession of an account ID alone must not be accepted (§1.1)
    assert verify_session("acct-001") is None


def test_bare_email_is_not_a_valid_token():
    assert verify_session("user@example.com") is None


def test_get_account_id_from_session_dict_with_token():
    token = create_session_token("acct-002")
    session = {"token": token}
    assert get_account_id(session) == "acct-002"


def test_get_account_id_caches_result():
    token = create_session_token("acct-003")
    session = {"token": token}
    first = get_account_id(session)
    # Invalidate the token value; cached result should still be used
    session["token"] = ""
    second = get_account_id(session)
    assert first == second == "acct-003"


def test_get_account_id_no_token_returns_none():
    session = {}
    assert get_account_id(session) is None
