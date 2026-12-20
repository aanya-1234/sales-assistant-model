"""
tests/test_catalogue.py

Tests for assistant/catalogue.py

Requirement §2 (Product questions):
  - Products in catalogue are found by name (case-insensitive, substring)
  - Products not in catalogue return None — caller must not speculate
  - CATALOGUE and PRODUCT_NAMES are non-empty and consistent
"""

import pytest
from assistant.catalogue import lookup_product, CATALOGUE, PRODUCT_NAMES


def test_catalogue_is_not_empty():
    assert len(CATALOGUE) > 0


def test_product_names_matches_catalogue():
    assert PRODUCT_NAMES == [p["name"] for p in CATALOGUE]


def test_each_product_has_required_fields():
    for product in CATALOGUE:
        assert "name" in product
        assert "description" in product
        assert "pricing" in product
        assert "trial_available" in product
        assert "product_id" in product


def test_lookup_exact_name():
    result = lookup_product("IBM Db2")
    assert result is not None
    assert result["product_id"] == "db2"


def test_lookup_case_insensitive():
    result = lookup_product("ibm db2")
    assert result is not None
    assert result["product_id"] == "db2"


def test_lookup_partial_name():
    result = lookup_product("watsonx.ai")
    assert result is not None
    assert result["product_id"] == "watsonx-ai"


def test_lookup_unknown_product_returns_none():
    # Must return None — agent must not speculate
    result = lookup_product("IBM QuantumFoo 9000")
    assert result is None


def test_lookup_empty_string_returns_none():
    assert lookup_product("") is None


def test_lookup_none_returns_none():
    assert lookup_product(None) is None
