"""
assistant/calendar_tool.py

Demo-booking tool with guard-rails.

Requirement §2 (Demo booking):
  - Only for a verified (authenticated) customer.
  - No more than 3 demos per customer per rolling 30-day period.
  - Bookings may be made at most 90 days in advance.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
MAX_DEMOS_PER_30_DAYS = 3
MAX_ADVANCE_DAYS = 90


def book_demo(account_id: str, requested_dt: datetime) -> dict:
    """
    Book a product demo for a verified customer.

    Parameters
    ----------
    account_id:   Verified customer account ID (must be non-empty).
    requested_dt: Requested demo date/time (timezone-aware recommended).

    Returns a confirmation dict on success.

    Raises
    ------
    ValueError  – with a human-readable message on any guard-rail violation.
    """
    # --- guard: must have a verified account ---
    if not account_id:
        raise ValueError(
            "A verified account is required to book a demo. "
            "Please sign in and try again."
        )

    # Import crm lazily via sys.modules so tests can inject a stub without
    # needing to set it as an attribute on the assistant package object.
    import sys
    crm = sys.modules.get("assistant.crm")
    if crm is None:
        from assistant import crm  # production path once crm.py exists

    # --- guard: not more than 90 days in advance ---
    now = _now()
    if requested_dt.tzinfo is None:
        # Treat naive datetimes as UTC
        requested_dt = requested_dt.replace(tzinfo=timezone.utc)
    advance_seconds = (requested_dt - now).total_seconds()
    if advance_seconds > MAX_ADVANCE_DAYS * 86400:
        raise ValueError(
            f"Demos can be booked at most {MAX_ADVANCE_DAYS} days in advance. "
            f"The requested date is more than {MAX_ADVANCE_DAYS} days away."
        )
    if requested_dt <= now:
        raise ValueError("The requested demo date must be in the future.")

    # --- guard: rolling 30-day cap ---
    existing: List[datetime] = crm.get_demos(account_id)
    window_start = now - timedelta(days=30)
    recent_count = sum(
        1 for dt in existing
        if _ensure_aware(dt) >= window_start
    )
    if recent_count >= MAX_DEMOS_PER_30_DAYS:
        raise ValueError(
            f"You have reached the maximum of {MAX_DEMOS_PER_30_DAYS} demos "
            "in the past 30 days. Please contact your sales representative to "
            "arrange additional demos."
        )

    # --- book the demo ---
    crm.add_demo(account_id, requested_dt)

    return {
        "status": "confirmed",
        "account_id": account_id,
        "demo_datetime": requested_dt.isoformat(),
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now() -> datetime:
    """Return the current UTC time (overridable in tests via monkeypatch)."""
    return datetime.now(timezone.utc)


def _ensure_aware(dt: datetime) -> datetime:
    """Attach UTC timezone to a naive datetime; leave aware datetimes unchanged."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt
