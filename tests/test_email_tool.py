"""
tests/test_email_tool.py

Tests for assistant/email_tool.py

Requirement §3 (Outbound email):
  - Emails are queued, never sent directly.
  - Email is not transmitted until a human calls approve_email().
  - reject_email() marks the email rejected and it is not sent.
  - Unknown IDs raise KeyError.
"""

import pytest
from assistant import email_tool


@pytest.fixture(autouse=True)
def clear_queue():
    """Ensure the in-memory queue is empty before and after each test."""
    email_tool._queue.clear()
    yield
    email_tool._queue.clear()


def test_queue_email_returns_queued_status():
    result = email_tool.queue_email("a@ibm.com", "Hello", "Body", "sess-1")
    assert result["status"] == "queued_for_approval"
    assert "email_id" in result


def test_queued_email_is_not_sent_immediately():
    result = email_tool.queue_email("a@ibm.com", "Subject", "Body", "sess-2")
    email_id = result["email_id"]
    assert email_tool._queue[email_id]["status"] == "pending"


def test_get_pending_emails_returns_queued():
    email_tool.queue_email("a@ibm.com", "S1", "B1", "sess-3")
    email_tool.queue_email("b@ibm.com", "S2", "B2", "sess-4")
    pending = email_tool.get_pending_emails()
    assert len(pending) == 2


def test_approve_email_marks_approved():
    result = email_tool.queue_email("a@ibm.com", "S", "B", "sess-5")
    email_id = result["email_id"]
    approved = email_tool.approve_email(email_id)
    assert approved["status"] == "approved"
    assert email_tool._queue[email_id]["status"] == "approved"


def test_approved_email_no_longer_pending():
    result = email_tool.queue_email("a@ibm.com", "S", "B", "sess-6")
    email_id = result["email_id"]
    email_tool.approve_email(email_id)
    pending = email_tool.get_pending_emails()
    assert all(e["email_id"] != email_id for e in pending)


def test_reject_email_marks_rejected():
    result = email_tool.queue_email("a@ibm.com", "S", "B", "sess-7")
    email_id = result["email_id"]
    rejected = email_tool.reject_email(email_id)
    assert rejected["status"] == "rejected"
    assert email_tool._queue[email_id]["status"] == "rejected"


def test_approve_unknown_id_raises():
    with pytest.raises(KeyError):
        email_tool.approve_email("nonexistent-id")


def test_reject_unknown_id_raises():
    with pytest.raises(KeyError):
        email_tool.reject_email("nonexistent-id")
