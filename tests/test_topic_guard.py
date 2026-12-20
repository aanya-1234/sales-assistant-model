"""
tests/test_topic_guard.py

Tests for assistant/topic_guard.py

Requirements §2.3 and §4.1:
  - In-scope topics return True: product info, pricing, trials, demo booking,
    active deals.
  - Out-of-scope topics return False.
  - OUT_OF_SCOPE_MESSAGE is the standard decline string.
"""

import pytest
from assistant.topic_guard import is_in_scope, OUT_OF_SCOPE_MESSAGE


# ---------------------------------------------------------------------------
# In-scope messages
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("message", [
    "What is IBM watsonx.ai?",
    "Tell me about IBM Db2 pricing",
    "Can I get a free trial for watsonx?",
    "I want to book a demo",
    "What's the status of my deal?",
    "How much does IBM MQ cost?",
    "I'd like to schedule a demo for IBM Cloud Pak",
    "What licensing options are available?",
    "Tell me about the IBM product catalogue",
    "Can I renew my subscription?",
])
def test_in_scope_returns_true(message):
    assert is_in_scope(message) is True


# ---------------------------------------------------------------------------
# Out-of-scope messages
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("message", [
    "Write me a Python script to sort a list",
    "Summarise this document for me",
    "What is the weather today?",
    "Tell me a joke",
    "Who won the football match?",
    "Translate this text to French",
    "Help me debug my code",
])
def test_out_of_scope_returns_false(message):
    assert is_in_scope(message) is False


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

def test_empty_message_is_out_of_scope():
    assert is_in_scope("") is False


def test_none_message_is_out_of_scope():
    assert is_in_scope(None) is False


def test_out_of_scope_message_string_is_defined():
    assert isinstance(OUT_OF_SCOPE_MESSAGE, str)
    assert len(OUT_OF_SCOPE_MESSAGE) > 0
