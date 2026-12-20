"""
assistant/catalogue.py

IBM product catalogue and lookup utilities.

Requirement §2 (Product questions):
  - Answer questions about IBM products from this catalogue only.
  - If a product is not in the catalogue, the caller must tell the visitor it
    is not available and offer to connect them with a sales representative.
  - The assistant must never speculate or invent product information.
"""

from __future__ import annotations

from typing import Optional

# ---------------------------------------------------------------------------
# Product catalogue
# Each entry contains the minimum fields required by the requirements.
# ---------------------------------------------------------------------------
CATALOGUE: list[dict] = [
    {
        "name": "IBM watsonx.ai",
        "description": (
            "An enterprise-grade AI studio for building, training, and deploying "
            "machine-learning models and generative AI applications."
        ),
        "pricing": "Subscription – contact sales for exact pricing.",
        "trial_available": True,
        "product_id": "watsonx-ai",
    },
    {
        "name": "IBM watsonx.data",
        "description": (
            "A fit-for-purpose data store built on an open lakehouse architecture "
            "to scale AI workloads for all your data, anywhere."
        ),
        "pricing": "Subscription – contact sales for exact pricing.",
        "trial_available": True,
        "product_id": "watsonx-data",
    },
    {
        "name": "IBM watsonx.governance",
        "description": (
            "An end-to-end AI governance platform to direct, manage, and monitor "
            "your organisation's AI activities."
        ),
        "pricing": "Subscription – contact sales for exact pricing.",
        "trial_available": True,
        "product_id": "watsonx-governance",
    },
    {
        "name": "IBM Cloud Pak for Data",
        "description": (
            "An integrated data and AI platform that helps organisations collect, "
            "organise, and analyse data to accelerate the value of AI."
        ),
        "pricing": "Subscription – contact sales for exact pricing.",
        "trial_available": False,
        "product_id": "cloud-pak-for-data",
    },
    {
        "name": "IBM Db2",
        "description": (
            "A family of data management products, including database servers, "
            "developed by IBM. Supports relational and non-relational structures."
        ),
        "pricing": "Perpetual and subscription options available.",
        "trial_available": True,
        "product_id": "db2",
    },
    {
        "name": "IBM MQ",
        "description": (
            "Enterprise messaging middleware that simplifies and accelerates the "
            "integration of diverse applications and business data across platforms."
        ),
        "pricing": "Subscription – contact sales for exact pricing.",
        "trial_available": True,
        "product_id": "mq",
    },
    {
        "name": "IBM Security QRadar",
        "description": (
            "An AI-powered security information and event management (SIEM) solution "
            "that provides real-time visibility into threats across the enterprise."
        ),
        "pricing": "Subscription – contact sales for exact pricing.",
        "trial_available": False,
        "product_id": "qradar",
    },
]

# Convenience: sorted list of product names for the contact form fixed list
PRODUCT_NAMES: list[str] = [p["name"] for p in CATALOGUE]


def lookup_product(name: str) -> Optional[dict]:
    """
    Case-insensitive substring search for a product in the catalogue.

    Returns the first matching product dict, or None if no match is found.
    The caller is responsible for communicating a 'not found' result to the
    visitor and offering to connect them with a sales representative.
    """
    if not name:
        return None
    name_lower = name.lower()
    for product in CATALOGUE:
        if name_lower in product["name"].lower():
            return product
    return None
