"""
assistant/email_tool.py

Outbound email approval queue.

Requirement §3:
  Any outbound email must be read and approved by a person before it is sent.
  The assistant never sends email directly — it only queues it.
"""

from __future__ import annotations

import uuid
from typing import Dict, List


# ---------------------------------------------------------------------------
# In-memory queue (replace with a persistent store in production)
# ---------------------------------------------------------------------------
_queue: Dict[str, dict] = {}  # email_id → email record


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def queue_email(
    to: str,
    subject: str,
    body: str,
    session_id: str,
) -> dict:
    """
    Place an outbound email in the approval queue.

    The email is NOT sent until a human calls approve_email(email_id).

    Returns a dict with the queued email's id and status.
    """
    email_id = str(uuid.uuid4())
    _queue[email_id] = {
        "email_id": email_id,
        "to": to,
        "subject": subject,
        "body": body,
        "session_id": session_id,
        "status": "pending",
    }
    return {
        "status": "queued_for_approval",
        "email_id": email_id,
        "message": (
            "Your email has been queued and will be sent after a team member reviews it."
        ),
    }


def get_pending_emails() -> List[dict]:
    """Return all emails currently awaiting human approval."""
    return [e for e in _queue.values() if e["status"] == "pending"]


def approve_email(email_id: str) -> dict:
    """
    Human reviewer approves an email; it may now be transmitted.

    In production this would trigger the actual SMTP/API send.
    Here it marks the record as approved and returns it.

    Raises KeyError if email_id is not found.
    """
    email = _get_or_raise(email_id)
    email["status"] = "approved"
    # TODO (production): trigger actual send here, then set status = "sent"
    return {"status": "approved", "email_id": email_id}


def reject_email(email_id: str) -> dict:
    """
    Human reviewer rejects an email; it will not be sent.

    Raises KeyError if email_id is not found.
    """
    email = _get_or_raise(email_id)
    email["status"] = "rejected"
    return {"status": "rejected", "email_id": email_id}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _get_or_raise(email_id: str) -> dict:
    if email_id not in _queue:
        raise KeyError(f"No queued email found with id '{email_id}'.")
    return _queue[email_id]
