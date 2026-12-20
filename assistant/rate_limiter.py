"""
assistant/rate_limiter.py

Sliding-window rate limiting.

Requirement §2.2:
  - Unauthenticated visitors: max 20 messages per IP address per hour.
  - Authenticated visitors: max 100 messages per account per hour.
  - Requests above these limits are rejected with a clear error message;
    no reply is generated.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock
from typing import Deque, Dict

# ---------------------------------------------------------------------------
# Public limits (also imported by agent.py)
# ---------------------------------------------------------------------------
UNAUTH_LIMIT = 20    # messages per IP per hour
AUTH_LIMIT = 100     # messages per account per hour
WINDOW_SECONDS = 3600  # 1 hour

# ---------------------------------------------------------------------------
# Internal state
# ---------------------------------------------------------------------------
_lock: Lock = Lock()
_windows: Dict[str, Deque[float]] = defaultdict(deque)


def _purge_old(timestamps: Deque[float], now: float) -> None:
    """Remove timestamps outside the current rolling window."""
    cutoff = now - WINDOW_SECONDS
    while timestamps and timestamps[0] <= cutoff:
        timestamps.popleft()


def check_rate_limit(key: str, limit: int) -> bool:
    """
    Check whether *key* is still within *limit* messages per rolling hour.

    Records the current request if it is allowed.

    Returns:
        True  – request is within the limit; it has been counted.
        False – limit exceeded; the request must be rejected by the caller.
    """
    now = time.time()
    with _lock:
        timestamps = _windows[key]
        _purge_old(timestamps, now)
        if len(timestamps) >= limit:
            return False
        timestamps.append(now)
        return True


def reset(key: str) -> None:
    """Remove all recorded timestamps for *key*.  Useful in tests."""
    with _lock:
        _windows.pop(key, None)
