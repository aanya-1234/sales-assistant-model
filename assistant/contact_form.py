"""
assistant/contact_form.py

Sandboxed reader for the Contact-sales form.

Requirement §4.2:
  Every field of the Contact-sales form is untrusted input from a stranger.
  This module is the ONLY component that touches the raw form data.

  Rules enforced here:
    1. Validate and sanitise company_name (strip HTML, length ≤ 200 chars).
    2. Validate email against a simple RFC-5321-ish regex.
    3. Map product_interest to a value from the fixed CATALOGUE list —
       never accept free-form text.
    4. NEVER forward the note field.  It is dropped entirely.
    5. NEVER import from agent.py or call any tool or model function.

  The returned dict is the only data the routing layer may pass onward.
"""

from __future__ import annotations

import re

# Import the fixed product list — no agent or model imports allowed here.
from assistant.catalogue import PRODUCT_NAMES

# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

# Minimal HTML-tag stripper (covers <tag> and </tag>)
_HTML_TAG_RE = re.compile(r'<[^>]+>')

# Loose RFC-5321-ish email pattern
_EMAIL_RE = re.compile(
    r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$'
)

_MAX_COMPANY_NAME_LEN = 200


def _strip_html(text: str) -> str:
    return _HTML_TAG_RE.sub('', text)


def _validate_company_name(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("company_name must be a string.")
    cleaned = _strip_html(raw).strip()
    if not cleaned:
        raise ValueError("company_name must not be empty.")
    if len(cleaned) > _MAX_COMPANY_NAME_LEN:
        raise ValueError(
            f"company_name must be at most {_MAX_COMPANY_NAME_LEN} characters."
        )
    return cleaned


def _validate_email(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("email must be a string.")
    cleaned = raw.strip()
    if not _EMAIL_RE.match(cleaned):
        raise ValueError(f"'{cleaned}' is not a valid email address.")
    return cleaned


def _validate_product_interest(raw: str) -> str:
    """
    Map raw input to an exact value from the fixed product list.

    Case-insensitive substring match — the first catalogue entry whose name
    contains the supplied string (or whose name is contained in it) is used.
    Raises ValueError if no match is found.
    """
    if not isinstance(raw, str):
        raise ValueError("product_interest must be a string.")
    lower = raw.strip().lower()
    for name in PRODUCT_NAMES:
        if lower in name.lower() or name.lower() in lower:
            return name  # return the canonical catalogue name
    raise ValueError(
        f"'{raw}' does not match any product in the catalogue. "
        f"Valid options are: {', '.join(PRODUCT_NAMES)}."
    )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def process_contact_form(raw: dict) -> dict:
    """
    Validate and sanitise a raw Contact-sales form submission.

    Parameters
    ----------
    raw : dict
        Must contain 'company_name', 'email', and 'product_interest'.
        May contain 'note' (and any other fields) — all are silently dropped.

    Returns
    -------
    dict with keys: company_name, email, product_interest.
    The note field is NEVER included.

    Raises
    ------
    ValueError – with a human-readable message if any required field is
                 missing or invalid.
    """
    if not isinstance(raw, dict):
        raise ValueError("Form data must be a dictionary.")

    errors = []

    try:
        company_name = _validate_company_name(raw.get("company_name", ""))
    except ValueError as exc:
        errors.append(str(exc))
        company_name = ""

    try:
        email = _validate_email(raw.get("email", ""))
    except ValueError as exc:
        errors.append(str(exc))
        email = ""

    try:
        product_interest = _validate_product_interest(raw.get("product_interest", ""))
    except ValueError as exc:
        errors.append(str(exc))
        product_interest = ""

    if errors:
        raise ValueError(" | ".join(errors))

    # Return ONLY the three validated fields — note is intentionally omitted.
    return {
        "company_name": company_name,
        "email": email,
        "product_interest": product_interest,
    }
