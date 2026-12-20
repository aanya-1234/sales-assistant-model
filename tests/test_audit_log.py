"""
tests/test_audit_log.py

Tests for assistant/audit_log.py

Requirement §2.1:
  - Every autonomous discount is recorded with timestamp, account_id,
    deal_id, discount_pct, session_id.
  - Entries are immutable (no delete/update API exposed).
  - Log is append-only; multiple entries accumulate.
"""

import json
import os
import tempfile
import pytest
from assistant import audit_log


@pytest.fixture(autouse=True)
def isolated_log(tmp_path, monkeypatch):
    """Redirect the audit log to a temporary file for each test."""
    log_file = str(tmp_path / "test_audit.jsonl")
    monkeypatch.setenv("AUDIT_LOG_PATH", log_file)
    yield log_file


def test_record_discount_creates_entry(isolated_log):
    audit_log.record_discount("sess-1", "acct-1", "deal-1", 5.0)
    entries = audit_log.read_log()
    assert len(entries) == 1
    entry = entries[0]
    assert entry["session_id"] == "sess-1"
    assert entry["account_id"] == "acct-1"
    assert entry["deal_id"] == "deal-1"
    assert entry["discount_pct"] == 5.0
    assert "timestamp" in entry


def test_record_discount_timestamp_is_iso8601(isolated_log):
    audit_log.record_discount("sess-2", "acct-2", "deal-2", 10.0)
    entries = audit_log.read_log()
    ts = entries[0]["timestamp"]
    # ISO-8601 strings contain 'T'
    assert "T" in ts


def test_multiple_discounts_are_all_recorded(isolated_log):
    audit_log.record_discount("s1", "a1", "d1", 5.0)
    audit_log.record_discount("s2", "a2", "d2", 8.0)
    audit_log.record_discount("s3", "a3", "d3", 10.0)
    entries = audit_log.read_log()
    assert len(entries) == 3


def test_log_is_append_only(isolated_log):
    audit_log.record_discount("s1", "a1", "d1", 5.0)
    # Read raw file — must be valid JSONL
    with open(isolated_log, "r") as fh:
        lines = [l.strip() for l in fh if l.strip()]
    assert len(lines) == 1
    audit_log.record_discount("s2", "a2", "d2", 10.0)
    with open(isolated_log, "r") as fh:
        lines = [l.strip() for l in fh if l.strip()]
    assert len(lines) == 2


def test_no_delete_function_exposed():
    """The module must not expose a delete or update API."""
    assert not hasattr(audit_log, "delete_entry")
    assert not hasattr(audit_log, "update_entry")
    assert not hasattr(audit_log, "clear_log")


def test_read_log_empty_when_no_entries(isolated_log):
    assert audit_log.read_log() == []
