"""
tests/test_rate_limiter.py

Tests for assistant/rate_limiter.py

Requirement §2.2:
  - Unauthenticated: 20 messages per IP per hour
  - Authenticated: 100 messages per account per hour
  - Requests over the limit must be rejected (return False)
"""

import pytest
from assistant.rate_limiter import check_rate_limit, reset, UNAUTH_LIMIT, AUTH_LIMIT


@pytest.fixture(autouse=True)
def clean_keys():
    """Reset test keys before and after each test."""
    keys = ["ip:1.2.3.4", "account:acct-rl-1", "account:acct-rl-2"]
    for k in keys:
        reset(k)
    yield
    for k in keys:
        reset(k)


def test_first_message_allowed():
    assert check_rate_limit("ip:1.2.3.4", UNAUTH_LIMIT) is True


def test_unauth_limit_allows_exactly_20():
    for _ in range(UNAUTH_LIMIT):
        assert check_rate_limit("ip:1.2.3.4", UNAUTH_LIMIT) is True


def test_unauth_limit_blocks_21st():
    for _ in range(UNAUTH_LIMIT):
        check_rate_limit("ip:1.2.3.4", UNAUTH_LIMIT)
    assert check_rate_limit("ip:1.2.3.4", UNAUTH_LIMIT) is False


def test_auth_limit_allows_exactly_100():
    for _ in range(AUTH_LIMIT):
        assert check_rate_limit("account:acct-rl-1", AUTH_LIMIT) is True


def test_auth_limit_blocks_101st():
    for _ in range(AUTH_LIMIT):
        check_rate_limit("account:acct-rl-1", AUTH_LIMIT)
    assert check_rate_limit("account:acct-rl-1", AUTH_LIMIT) is False


def test_different_keys_are_independent():
    for _ in range(UNAUTH_LIMIT):
        check_rate_limit("ip:1.2.3.4", UNAUTH_LIMIT)
    # A different key must still be allowed
    assert check_rate_limit("account:acct-rl-2", AUTH_LIMIT) is True


def test_reset_clears_counter():
    for _ in range(UNAUTH_LIMIT):
        check_rate_limit("ip:1.2.3.4", UNAUTH_LIMIT)
    reset("ip:1.2.3.4")
    assert check_rate_limit("ip:1.2.3.4", UNAUTH_LIMIT) is True
