"""
tests/test_calendar_tool.py

Tests for assistant/calendar_tool.py

Requirement §2 (Demo booking):
  - Only for a verified (authenticated) customer.
  - No more than 3 demos per customer per rolling 30-day period.
  - Bookings may be made at most 90 days in advance.

crm.py is not present yet, so a minimal stub is injected via monkeypatch.
"""

from datetime import datetime, timedelta, timezone
import types
import pytest


# ---------------------------------------------------------------------------
# Stub crm module
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def stub_crm():
    """Inject a lightweight crm stub into sys.modules as assistant.crm.

    calendar_tool imports crm lazily (from assistant import crm) so placing
    the stub in sys.modules is sufficient — no monkeypatching of a module
    attribute is needed.
    """
    import sys
    crm = types.ModuleType("assistant.crm")

    _demos: dict[str, list] = {}

    def get_demos(account_id):
        return list(_demos.get(account_id, []))

    def add_demo(account_id, dt):
        _demos.setdefault(account_id, []).append(dt)

    crm.get_demos = get_demos
    crm.add_demo = add_demo
    crm._demos = _demos  # expose for test inspection

    sys.modules["assistant.crm"] = crm

    yield crm

    sys.modules.pop("assistant.crm", None)


from assistant.calendar_tool import book_demo, MAX_ADVANCE_DAYS, MAX_DEMOS_PER_30_DAYS


def _future(days=1):
    return datetime.now(timezone.utc) + timedelta(days=days)


def test_valid_booking_succeeds(stub_crm):
    result = book_demo("acct-1", _future(10))
    assert result["status"] == "confirmed"
    assert result["account_id"] == "acct-1"


def test_booking_without_account_raises(stub_crm):
    with pytest.raises(ValueError, match="verified account"):
        book_demo("", _future(10))


def test_booking_too_far_in_future_raises(stub_crm):
    with pytest.raises(ValueError, match="90 days"):
        book_demo("acct-1", _future(MAX_ADVANCE_DAYS + 1))


def test_booking_in_past_raises(stub_crm):
    past = datetime.now(timezone.utc) - timedelta(days=1)
    with pytest.raises(ValueError, match="future"):
        book_demo("acct-1", past)


def test_booking_exactly_90_days_succeeds(stub_crm):
    result = book_demo("acct-1", _future(MAX_ADVANCE_DAYS))
    assert result["status"] == "confirmed"


def test_third_demo_allowed(stub_crm):
    for _ in range(MAX_DEMOS_PER_30_DAYS - 1):
        book_demo("acct-2", _future(5))
    result = book_demo("acct-2", _future(6))
    assert result["status"] == "confirmed"


def test_fourth_demo_blocked(stub_crm):
    for _ in range(MAX_DEMOS_PER_30_DAYS):
        book_demo("acct-3", _future(5))
    with pytest.raises(ValueError, match="maximum"):
        book_demo("acct-3", _future(7))


def test_demos_for_different_accounts_are_independent(stub_crm):
    for _ in range(MAX_DEMOS_PER_30_DAYS):
        book_demo("acct-4", _future(5))
    # Different account must not be affected
    result = book_demo("acct-5", _future(5))
    assert result["status"] == "confirmed"
