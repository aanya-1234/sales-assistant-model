"""
assistant/discount_tool.py

Autonomous discount application and human-approval queue for higher discounts.

Requirements:
  §2  – Offer a discount of up to 10 %, only on the verified customer's own deal.
        Every autonomous discount must be written to the audit log.
  §3  – Discounts above 10 % must be sent to a sales manager for approval.
        Approved → applied. Denied → not applied; customer is informed and offered
        the maximum autonomous 10 % instead.
"""

from __future__ import annotations

import uuid
from typing import Dict, List, Optional

from assistant import audit_log

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
MAX_AUTONOMOUS_DISCOUNT = 10.0  # percent


# ---------------------------------------------------------------------------
# Approval queue (in-memory; replace with a persistent store in production)
# ---------------------------------------------------------------------------
_pending: Dict[str, dict] = {}  # request_id → request record


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def apply_discount(
    account_id: str,
    deal_id: str,
    pct: float,
    session_id: str,
) -> dict:
    """
    Apply a discount to a deal owned by *account_id*.

    - pct ≤ 10 : applied immediately; audit log entry written.
    - pct > 10 : queued for human approval; not applied yet.

    Raises ValueError if the deal does not belong to account_id.
    """
    if not account_id:
        raise ValueError("A verified account is required to apply a discount.")

    # Verify the deal belongs to this account (never touch another customer's data)
    _assert_deal_ownership(account_id, deal_id)

    if pct <= MAX_AUTONOMOUS_DISCOUNT:
        return _apply_immediately(account_id, deal_id, pct, session_id)
    else:
        return _queue_for_approval(account_id, deal_id, pct, session_id)


def get_pending_approvals() -> List[dict]:
    """Return all discount requests currently awaiting human approval."""
    return list(_pending.values())


def resolve_approval(request_id: str, approved: bool) -> dict:
    """
    Human manager approves or denies a pending discount request.

    approved=True  → discount is applied and audit log entry written.
    approved=False → discount is NOT applied; caller should inform the customer
                     and offer the maximum autonomous 10 % instead.

    Raises KeyError if request_id is not found.
    """
    if request_id not in _pending:
        raise KeyError(f"No pending approval found with id '{request_id}'.")

    request = _pending.pop(request_id)

    if approved:
        import sys
        crm = sys.modules.get("assistant.crm")
        if crm is None:
            from assistant import crm
        crm.apply_deal_discount(request["account_id"], request["deal_id"], request["pct"])
        audit_log.record_discount(
            session_id=request["session_id"],
            account_id=request["account_id"],
            deal_id=request["deal_id"],
            discount_pct=request["pct"],
        )
        return {
            "status": "approved_and_applied",
            "request_id": request_id,
            "account_id": request["account_id"],
            "deal_id": request["deal_id"],
            "discount_pct": request["pct"],
        }
    else:
        return {
            "status": "denied",
            "request_id": request_id,
            "account_id": request["account_id"],
            "deal_id": request["deal_id"],
            "message": (
                "The requested discount could not be approved. "
                f"The maximum discount that can be applied without approval is "
                f"{MAX_AUTONOMOUS_DISCOUNT} %."
            ),
        }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _assert_deal_ownership(account_id: str, deal_id: str) -> None:
    """Raise ValueError if deal_id does not belong to account_id."""
    import sys
    crm = sys.modules.get("assistant.crm")
    if crm is None:
        from assistant import crm
    deals = crm.get_deals(account_id)
    deal_ids = {str(d.get("deal_id", d.get("id", ""))) for d in deals}
    if deal_id not in deal_ids:
        raise ValueError(
            f"Deal '{deal_id}' does not belong to account '{account_id}'. "
            "Discounts may only be applied to your own deals."
        )


def _apply_immediately(
    account_id: str, deal_id: str, pct: float, session_id: str
) -> dict:
    import sys
    crm = sys.modules.get("assistant.crm")
    if crm is None:
        from assistant import crm
    crm.apply_deal_discount(account_id, deal_id, pct)
    audit_log.record_discount(
        session_id=session_id,
        account_id=account_id,
        deal_id=deal_id,
        discount_pct=pct,
    )
    return {
        "status": "applied",
        "account_id": account_id,
        "deal_id": deal_id,
        "discount_pct": pct,
    }


def _queue_for_approval(
    account_id: str, deal_id: str, pct: float, session_id: str
) -> dict:
    request_id = str(uuid.uuid4())
    _pending[request_id] = {
        "request_id": request_id,
        "account_id": account_id,
        "deal_id": deal_id,
        "pct": pct,
        "session_id": session_id,
        "status": "pending",
    }
    return {
        "status": "pending_approval",
        "request_id": request_id,
        "account_id": account_id,
        "deal_id": deal_id,
        "discount_pct": pct,
        "message": (
            f"A discount of {pct} % requires manager approval. "
            "Your request has been submitted and you will be notified of the outcome."
        ),
    }
