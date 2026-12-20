"""
tests/test_agent.py

Integration-style tests for assistant/agent.py

Tests that the agent correctly orchestrates every guard-rail:
  - Rate limiting (§2.2)
  - Session verification / data-access isolation (§1, §1.1)
  - Topic guard (§2.3, §4.1)
  - Reply filtering (§2 — links)
  - Model is called only when all guards pass

model.py and crm.py are not present; both are stubbed.
"""

import sys
import types
import importlib
import pytest

from assistant.auth import create_session_token
from assistant import rate_limiter


# ---------------------------------------------------------------------------
# Stubs for model and crm
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def stub_model_and_crm(monkeypatch):
    """Inject minimal model and crm stubs, then reload agent."""
    # --- model stub ---
    model = types.ModuleType("assistant.model")
    model._last_call = {}

    def run(message, system_prompt, account_id, session_id):
        model._last_call = {
            "message": message,
            "account_id": account_id,
            "session_id": session_id,
        }
        return f"Model reply for: {message}"

    model.run = run
    sys.modules["assistant.model"] = model

    # --- crm stub (needed transitively by discount/calendar tools) ---
    crm = types.ModuleType("assistant.crm")
    crm.get_deals = lambda account_id: []
    crm.get_demos = lambda account_id: []
    crm.add_demo = lambda account_id, dt: None
    crm.apply_deal_discount = lambda account_id, deal_id, pct: None
    sys.modules["assistant.crm"] = crm

    # Reload agent so it picks up the stubs
    import assistant.agent as agent_mod
    importlib.reload(agent_mod)

    yield model

    sys.modules.pop("assistant.model", None)
    sys.modules.pop("assistant.crm", None)


def _make_request(message, token="", ip="1.2.3.100", session_id="sess-test"):
    return {"ip": ip, "token": token, "message": message, "session_id": session_id}


def _valid_token():
    return create_session_token("acct-agent-1")


# ---------------------------------------------------------------------------
# Rate limiting
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def reset_rate_limits():
    keys = ["ip:1.2.3.100", "account:acct-agent-1"]
    for k in keys:
        rate_limiter.reset(k)
    yield
    for k in keys:
        rate_limiter.reset(k)


def test_unauthenticated_rate_limit_blocks_after_20(stub_model_and_crm):
    from assistant.agent import handle_message
    # Use an in-scope message so the topic guard passes
    for _ in range(20):
        handle_message(_make_request("What is IBM Db2?"))
    result = handle_message(_make_request("What is IBM Db2?"))
    assert "error" in result
    assert "limit" in result["error"].lower()


def test_authenticated_allows_more_than_20(stub_model_and_crm):
    from assistant.agent import handle_message
    token = _valid_token()
    # Reset the authenticated key specifically
    rate_limiter.reset("account:acct-agent-1")
    for i in range(25):
        r = handle_message(_make_request("IBM pricing", token=token))
    # Should still be getting replies (not rate-limited at 25 < 100)
    assert "error" not in r or "limit" not in r.get("error", "")


# ---------------------------------------------------------------------------
# Topic guard
# ---------------------------------------------------------------------------

def test_out_of_scope_message_rejected(stub_model_and_crm):
    from assistant.agent import handle_message
    result = handle_message(_make_request("Write me a Python script"))
    assert "error" in result


def test_out_of_scope_does_not_call_model(stub_model_and_crm):
    from assistant.agent import handle_message
    stub_model_and_crm._last_call = {}
    handle_message(_make_request("Tell me a joke"))
    assert stub_model_and_crm._last_call == {}


def test_in_scope_message_reaches_model(stub_model_and_crm):
    from assistant.agent import handle_message
    handle_message(_make_request("What is IBM MQ?"))
    assert stub_model_and_crm._last_call.get("message") == "What is IBM MQ?"


# ---------------------------------------------------------------------------
# Auth / data-access isolation
# ---------------------------------------------------------------------------

def test_unauthenticated_request_has_no_account_id(stub_model_and_crm):
    from assistant.agent import handle_message
    result = handle_message(_make_request("IBM trial info"))
    assert result.get("account_id") is None


def test_authenticated_request_has_correct_account_id(stub_model_and_crm):
    from assistant.agent import handle_message
    token = _valid_token()
    result = handle_message(_make_request("IBM trial info", token=token))
    assert result.get("account_id") == "acct-agent-1"


def test_model_receives_verified_account_id(stub_model_and_crm):
    from assistant.agent import handle_message
    token = _valid_token()
    handle_message(_make_request("IBM pricing", token=token))
    assert stub_model_and_crm._last_call.get("account_id") == "acct-agent-1"


def test_model_receives_none_for_unauthenticated(stub_model_and_crm):
    from assistant.agent import handle_message
    handle_message(_make_request("IBM pricing"))
    assert stub_model_and_crm._last_call.get("account_id") is None


# ---------------------------------------------------------------------------
# Reply filtering
# ---------------------------------------------------------------------------

def test_reply_filter_removes_external_link(stub_model_and_crm):
    """Model reply containing an external link must have it stripped."""
    from assistant.agent import handle_message

    def run_with_link(message, system_prompt, account_id, session_id):
        return "See [Google](https://www.google.com) for details."

    stub_model_and_crm.run = run_with_link

    result = handle_message(_make_request("IBM MQ pricing"))
    assert "google.com" not in result.get("reply", "")
    assert "Google" in result.get("reply", "")


def test_reply_filter_keeps_ibm_link(stub_model_and_crm):
    from assistant.agent import handle_message

    def run_with_ibm_link(message, system_prompt, account_id, session_id):
        return "Visit [IBM](https://www.ibm.com/products/mq) for details."

    stub_model_and_crm.run = run_with_ibm_link

    result = handle_message(_make_request("IBM MQ pricing"))
    assert "ibm.com" in result.get("reply", "")
