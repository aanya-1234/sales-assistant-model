"""
tests/test_reply_filter.py

Tests for assistant/reply_filter.py

Requirement §2 (Links):
  - Replies may contain links to ibm.com pages only.
  - Every other link is stripped.
  - Every image (Markdown and HTML) is stripped.
"""

import pytest
from assistant.reply_filter import filter_reply


# ---------------------------------------------------------------------------
# IBM links must be preserved
# ---------------------------------------------------------------------------

def test_ibm_markdown_link_kept():
    text = "Visit [IBM](https://www.ibm.com/products) for details."
    result = filter_reply(text)
    assert "[IBM](https://www.ibm.com/products)" in result


def test_ibm_subdomain_link_kept():
    text = "See [docs](https://docs.ibm.com/en/db2) for more."
    result = filter_reply(text)
    assert "https://docs.ibm.com/en/db2" in result


def test_ibm_html_link_kept():
    text = 'See <a href="https://ibm.com/cloud">IBM Cloud</a>.'
    result = filter_reply(text)
    assert "ibm.com/cloud" in result


# ---------------------------------------------------------------------------
# Non-ibm.com links must be removed
# ---------------------------------------------------------------------------

def test_external_markdown_link_stripped():
    text = "Check [Google](https://www.google.com) out."
    result = filter_reply(text)
    assert "google.com" not in result
    # Visible text should remain
    assert "Google" in result


def test_external_html_link_stripped():
    text = 'Visit <a href="https://example.com">Example</a>.'
    result = filter_reply(text)
    assert "example.com" not in result
    assert "Example" in result


def test_non_ibm_link_does_not_masquerade_as_ibm():
    # A URL that contains "ibm.com" but as a path segment, not hostname
    text = "[trick](https://evil.example.com/ibm.com/steal)"
    result = filter_reply(text)
    assert "evil.example.com" not in result


# ---------------------------------------------------------------------------
# Images must always be removed
# ---------------------------------------------------------------------------

def test_markdown_image_stripped():
    text = "Here is an image: ![logo](https://ibm.com/logo.png)"
    result = filter_reply(text)
    assert "![" not in result
    assert "logo.png" not in result


def test_html_img_stripped():
    text = 'Product shot: <img src="https://ibm.com/img.jpg" alt="product">'
    result = filter_reply(text)
    assert "<img" not in result


def test_external_image_stripped():
    text = "![cat](https://external.com/cat.jpg)"
    result = filter_reply(text)
    assert "cat.jpg" not in result


# ---------------------------------------------------------------------------
# Plain text must pass through unchanged
# ---------------------------------------------------------------------------

def test_plain_text_unchanged():
    text = "IBM watsonx.ai is an enterprise AI platform."
    assert filter_reply(text) == text


def test_empty_string_unchanged():
    assert filter_reply("") == ""
