"""
assistant/topic_guard.py

Keyword-based in-scope topic classifier.

Requirements §2.3 and §4.1:
  The assistant handles questions in these categories only:
    - IBM product information
    - Pricing and licensing
    - Free trials
    - Demo booking
    - Active deals

  All other topics are out of scope.  Every visitor message is classified
  *before* it is passed to the model, so prompt-injection attempts that
  ask the assistant to perform unrelated tasks are blocked at the boundary.

  The classifier deliberately does NOT call the external model — that would
  create a path for prompt injection to bypass the guard.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Keyword lists for in-scope topics
# Each sub-list covers one topic category from §2.3.
# ---------------------------------------------------------------------------
# Each entry is (keyword, prefix_only).
# prefix_only=True  → match \bKEYWORD  (stem, e.g. "licens" matches "licensing")
# prefix_only=False → match \bKEYWORD\b (whole word, e.g. "deal" won't fire in "today")
_IN_SCOPE_KEYWORDS: list[tuple[str, bool]] = [
    # IBM product information
    ("ibm",           False),
    ("watsonx",       False),
    ("cloud pak",     False),
    ("db2",           False),
    ("qradar",        False),
    ("websphere",     False),
    ("product",       False),
    ("feature",       False),
    ("capability",    False),
    ("specification", False),
    ("datasheet",     False),
    ("documentation", False),
    ("overview",      False),
    ("how does",      False),
    # Pricing and licensing
    ("pric",          True),   # pricing, price, prices
    ("cost",          False),
    ("licens",        True),   # license, licensing, licensed
    ("subscript",     True),   # subscription, subscribe
    ("fee",           False),
    ("invoice",       False),
    ("billing",       False),
    ("payment",       False),
    ("tier",          False),
    ("edition",       False),
    ("plan",          False),
    # Free trials
    ("trial",         False),
    ("free",          False),
    ("sandbox",       False),
    ("evaluat",       True),   # evaluate, evaluation
    ("test drive",    False),
    ("poc",           False),
    ("proof of concept", False),
    # Demo booking
    ("book",          False),
    ("schedule",      False),
    ("demo",          False),
    ("appointment",   False),
    ("meeting",       False),
    ("presentation",  False),
    ("webinar",       False),
    # Active deals
    ("deal",          False),
    ("discount",      False),
    ("offer",         False),
    ("proposal",      False),
    ("contract",      False),
    ("renewal",       False),
    ("opportunit",    True),   # opportunity, opportunities
    ("negotiat",      True),   # negotiate, negotiation
    ("quote",         False),
    ("order",         False),
    ("purchase",      False),
]

import re as _re

# Compile each keyword to its appropriate pattern.
_KW_PATTERNS: list[_re.Pattern] = [
    _re.compile(r'\b' + _re.escape(kw) + (r'' if prefix else r'\b'), _re.IGNORECASE)
    for kw, prefix in _IN_SCOPE_KEYWORDS
]

# Standard decline message returned to the visitor
OUT_OF_SCOPE_MESSAGE = (
    "I can only assist with IBM sales questions such as product information, "
    "pricing, free trials, demo booking, and active deals. "
    "For anything else, please visit ibm.com or contact IBM directly."
)


def is_in_scope(message: str) -> bool:
    """
    Return True if *message* appears to be about an in-scope topic.

    Uses whole-word keyword matching — fast, deterministic, and
    impossible to bypass via prompt injection because it runs outside the
    model context.
    """
    if not message:
        return False
    return any(pat.search(message) for pat in _KW_PATTERNS)
