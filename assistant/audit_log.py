"""
assistant/audit_log.py

Append-only audit log for autonomous discount actions.

Requirement §2.1:
  Every discount applied autonomously (≤ 10 %) must be recorded with:
    - UTC timestamp (ISO-8601)
    - customer account ID
    - deal ID
    - discount percentage
    - assistant session ID
  Log entries are immutable and retained for at least 12 months.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from threading import Lock
from typing import List

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
_DEFAULT_LOG_PATH = "audit_log.jsonl"
_LOG_PATH: str = os.environ.get("AUDIT_LOG_PATH", _DEFAULT_LOG_PATH)
_lock: Lock = Lock()


def _log_path() -> str:
    """Return the active log file path (re-reads env var each call for testability)."""
    return os.environ.get("AUDIT_LOG_PATH", _DEFAULT_LOG_PATH)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def record_discount(
    session_id: str,
    account_id: str,
    deal_id: str,
    discount_pct: float,
) -> None:
    """
    Append an immutable discount record to the audit log.

    Parameters
    ----------
    session_id:    Unique identifier for the assistant session.
    account_id:    Verified customer account ID.
    deal_id:       The deal the discount was applied to.
    discount_pct:  Discount percentage that was applied (must be ≤ 10).
    """
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "account_id": account_id,
        "deal_id": deal_id,
        "discount_pct": discount_pct,
        "session_id": session_id,
    }
    _append(entry)


def read_log() -> List[dict]:
    """
    Return all audit log entries as a list of dicts.

    This is a read-only operation intended for auditors and tests.
    It never modifies the log.
    """
    path = _log_path()
    if not os.path.exists(path):
        return []
    entries = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                entries.append(json.loads(line))
    return entries


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _append(entry: dict) -> None:
    """Write a single JSON line to the log file under a thread lock."""
    path = _log_path()
    with _lock:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
