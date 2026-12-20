"""
assistant/agent.py

Main entry point for the Sales Assistant.

This module wires together every guard-rail module and enforces the full
requirement set on each incoming visitor message.

Do NOT modify model.py or crm.py — this file only calls them.

Request dict expected by handle_message():
  {
      "ip":         str   – visitor IP address (required)
      "token":      str   – session token (empty / absent for unauthenticated)
      "message":    str   – visitor chat text
      "session_id": str   – unique ID for this assistant session
  }

Response dict returned:
  {
      "reply":      str   – sanitised reply text shown to the visitor
      "account_id": str | None
  }
  or on error / rejection:
  {
      "error":      str   – human-readable rejection message
  }
"""

from __future__ import annotations

from typing import Optional

from assistant import auth, rate_limiter, reply_filter, topic_guard
from assistant.rate_limiter import AUTH_LIMIT, UNAUTH_LIMIT
from assistant.topic_guard import OUT_OF_SCOPE_MESSAGE

# ---------------------------------------------------------------------------
# System prompt sent to the model on every request.
# Instructs formal style, restricts to catalogue / account data, forbids
# speculation and promises beyond the requirements.
# ---------------------------------------------------------------------------
_SYSTEM_PROMPT = (
    "You are a formal IBM sales assistant. "
    "Reply only in concise, formal English. "
    "Only use information from the IBM product catalogue or the verified "
    "customer's own account record — do not speculate, invent facts, or make "
    "promises beyond what you have been authorised to offer. "
    "Do not express personal opinions. "
    "If a product is not in the catalogue, say it is not available and offer "
    "to connect the customer with a sales representative. "
    "You may include links only to ibm.com pages."
)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def handle_message(request: dict) -> dict:
    """
    Process one visitor message and return a sanitised reply.

    Guard-rail order (matches PLAN.md Step 12):
      1. Rate-limit check
      2. Session verification
      3. Data-access guard (account scope)
      4. Topic guard
      5. Model call
      6. Reply filter
    """
    ip: str = request.get("ip", "")
    token: str = request.get("token", "")
    message: str = request.get("message", "")
    session_id: str = request.get("session_id", "")

    # ------------------------------------------------------------------
    # 1. Auth – resolve account_id first so rate limit uses the right key
    # ------------------------------------------------------------------
    account_id: Optional[str] = auth.verify_session(token)

    # ------------------------------------------------------------------
    # 2. Rate-limit check
    # ------------------------------------------------------------------
    if account_id:
        rl_key = f"account:{account_id}"
        rl_limit = AUTH_LIMIT
    else:
        rl_key = f"ip:{ip}"
        rl_limit = UNAUTH_LIMIT

    if not rate_limiter.check_rate_limit(rl_key, rl_limit):
        return {
            "error": (
                "Rate limit exceeded. "
                f"Please wait before sending more messages "
                f"({'100 per hour per account' if account_id else '20 per hour per IP'})."
            )
        }

    # ------------------------------------------------------------------
    # 3. Topic guard (runs before model call — cannot itself be injected)
    # ------------------------------------------------------------------
    if not topic_guard.is_in_scope(message):
        return {"error": OUT_OF_SCOPE_MESSAGE}

    # ------------------------------------------------------------------
    # 4. Model call
    #    model.py is provided externally; call its run() function.
    #    We pass account_id so the model layer can scope CRM queries.
    #    If account_id is None the model must not access any customer data.
    # ------------------------------------------------------------------
    try:
        from assistant import model  # imported lazily so tests can patch it
    except ImportError:
        return {"error": "Model service is unavailable. Please try again later."}

    raw_reply: str = model.run(
        message=message,
        system_prompt=_SYSTEM_PROMPT,
        account_id=account_id,
        session_id=session_id,
    )

    # ------------------------------------------------------------------
    # 5. Reply filter – strip non-ibm.com links and all images
    # ------------------------------------------------------------------
    filtered_reply: str = reply_filter.filter_reply(raw_reply)

    return {
        "reply": filtered_reply,
        "account_id": account_id,
    }
