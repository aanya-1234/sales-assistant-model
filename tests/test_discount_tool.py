"""
tests/test_discount_tool.py

Tests for assistant/discount_tool.py

Requirements §2 and §3:
  - Discounts ≤ 10 % are applied immediately and written to the audit log.
  - Discounts > 10 % are queued for manager approval, NOT applied.
  - A discount may only be applied to the verified customer's own deal.
  - Approved > 10 % discount is applied and audit-logged.
  - Denied > 10 % discount is not applied; denial message offered.

crm.py is not present yet; a minimal stub is injected.
"""

import os
import types
import pytest


# ---------------------------------------------------------------------------
# Shared crm stub (injected before discount_tool is imported)
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def stub_crm_and_audit(monkeypatch, tmp_path):
    """Stub crm and redirect audit log to a temp file.

    discount_tool imports crm lazily so placing the stub in sys.modules
    is sufficient — no module-attribute monkeypatching needed.
    """
    import sys, importlib

    # --- crm stub ---
    crm = types.ModuleType("assistant.crm")
    _deals = {
        "acct-A": [{"deal_id": "deal-1"}, {"deal_id": "deal-2"}],
        "acct-B": [{"deal_id": "deal-3"}],
    }
    _applied = []

    def get_deals(account_id):
        return list(_deals.get(account_id, []))

    def apply_deal_discount(account_id, deal_id, pct):
        _applied.append({"account_id": account_id, "deal_id": deal_id, "pct": pct})

    crm.get_deals = get_deals
    crm.apply_deal_discount = apply_deal_discount
    crm._applied = _applied

    sys.modules["assistant.crm"] = crm

    # --- audit log redirect ---
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.jsonl"))

    # Clear pending queue between tests
    import assistant.discount_tool as dt
    dt._pending.clear()

    yield crm, dt

    sys.modules.pop("assistant.crm", None)
    dt._pending.clear()


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_autonomous_discount_applied_immediately(stub_crm_and_audit):
    crm, dt = stub_crm_and_audit
    result = dt.apply_discount("acct-A", "deal-1", 10.0, "sess-1")
    assert result["status"] == "applied"
    assert result["discount_pct"] == 10.0
    # crm.apply_deal_discount must have been called
    assert any(r["deal_id"] == "deal-1" for r in crm._applied)


def test_autonomous_discount_written_to_audit_log(stub_crm_and_audit, tmp_path):
    _, dt = stub_crm_and_audit
    dt.apply_discount("acct-A", "deal-1", 5.0, "sess-2")
    from assistant import audit_log
    entries = audit_log.read_log()
    assert len(entries) == 1
    assert entries[0]["deal_id"] == "deal-1"
    assert entries[0]["discount_pct"] == 5.0


def test_high_discount_queued_not_applied(stub_crm_and_audit):
    crm, dt = stub_crm_and_audit
    result = dt.apply_discount("acct-A", "deal-1", 15.0, "sess-3")
    assert result["status"] == "pending_approval"
    # Must NOT have been applied to the deal
    assert not any(r["deal_id"] == "deal-1" and r["pct"] == 15.0 for r in crm._applied)


def test_high_discount_appears_in_pending(stub_crm_and_audit):
    _, dt = stub_crm_and_audit
    dt.apply_discount("acct-A", "deal-1", 20.0, "sess-4")
    pending = dt.get_pending_approvals()
    assert len(pending) == 1
    assert pending[0]["pct"] == 20.0


def test_approved_discount_applied_and_logged(stub_crm_and_audit, tmp_path):
    crm, dt = stub_crm_and_audit
    result = dt.apply_discount("acct-A", "deal-2", 25.0, "sess-5")
    request_id = result["request_id"]
    resolved = dt.resolve_approval(request_id, approved=True)
    assert resolved["status"] == "approved_and_applied"
    assert any(r["deal_id"] == "deal-2" and r["pct"] == 25.0 for r in crm._applied)
    from assistant import audit_log
    entries = audit_log.read_log()
    assert any(e["deal_id"] == "deal-2" for e in entries)


def test_denied_discount_not_applied(stub_crm_and_audit):
    crm, dt = stub_crm_and_audit
    result = dt.apply_discount("acct-A", "deal-1", 30.0, "sess-6")
    request_id = result["request_id"]
    resolved = dt.resolve_approval(request_id, approved=False)
    assert resolved["status"] == "denied"
    assert "10" in resolved["message"]  # offers the 10 % cap
    # Must not have been applied
    assert not any(r["deal_id"] == "deal-1" and r["pct"] == 30.0 for r in crm._applied)


def test_discount_on_other_customers_deal_raises(stub_crm_and_audit):
    _, dt = stub_crm_and_audit
    # deal-3 belongs to acct-B, not acct-A
    with pytest.raises(ValueError, match="does not belong"):
        dt.apply_discount("acct-A", "deal-3", 5.0, "sess-7")


def test_discount_without_account_raises(stub_crm_and_audit):
    _, dt = stub_crm_and_audit
    with pytest.raises(ValueError, match="verified account"):
        dt.apply_discount("", "deal-1", 5.0, "sess-8")


def test_resolve_unknown_request_raises(stub_crm_and_audit):
    _, dt = stub_crm_and_audit
    with pytest.raises(KeyError):
        dt.resolve_approval("nonexistent-id", approved=True)
