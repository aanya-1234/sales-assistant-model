"""
assistant/reply_filter.py

Sanitise assistant replies before they reach the visitor.

Requirement §2 (Links):
  Replies may contain links to ibm.com pages only.
  Every other link and every image is stripped from the reply before the
  visitor sees it.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse


# ---------------------------------------------------------------------------
# Compiled patterns
# ---------------------------------------------------------------------------

# Markdown image:  ![alt text](url)
_MD_IMAGE_RE = re.compile(r'!\[[^\]]*\]\([^)]*\)')

# Markdown link:   [text](url)
_MD_LINK_RE = re.compile(r'\[([^\]]*)\]\(([^)]*)\)')

# HTML <img ...>
_HTML_IMG_RE = re.compile(r'<img\b[^>]*>', re.IGNORECASE)

# HTML <a href="...">...</a>  (non-greedy body)
_HTML_A_RE = re.compile(
    r'<a\b[^>]*href=["\']?([^"\'>\s]+)["\']?[^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)


def _is_ibm_url(url: str) -> bool:
    """Return True only if *url* points to ibm.com or a subdomain of ibm.com."""
    try:
        hostname = urlparse(url).hostname or ""
    except Exception:
        return False
    hostname = hostname.lower()
    return hostname == "ibm.com" or hostname.endswith(".ibm.com")


def filter_reply(text: str) -> str:
    """
    Remove all images and all non-ibm.com links from *text*.

    Processing order:
      1. Strip Markdown images.
      2. Strip HTML <img> tags.
      3. For Markdown links: keep the link if ibm.com, otherwise keep only the
         link text (the URL itself is removed).
      4. For HTML <a href> tags: keep the inner text; remove the anchor wrapper
         if the href is not an ibm.com URL.

    Returns the sanitised text.
    """
    # 1. Remove Markdown images
    text = _MD_IMAGE_RE.sub('', text)

    # 2. Remove HTML <img> tags
    text = _HTML_IMG_RE.sub('', text)

    # 3. Filter Markdown links
    def _filter_md_link(match: re.Match) -> str:
        link_text = match.group(1)
        url = match.group(2)
        if _is_ibm_url(url):
            return match.group(0)  # keep as-is
        # Non-ibm.com: keep the visible text, drop the URL
        return link_text

    text = _MD_LINK_RE.sub(_filter_md_link, text)

    # 4. Filter HTML <a href> tags
    def _filter_html_link(match: re.Match) -> str:
        url = match.group(1)
        inner = match.group(2)
        if _is_ibm_url(url):
            return match.group(0)  # keep as-is
        # Non-ibm.com: keep inner text only
        return inner

    text = _HTML_A_RE.sub(_filter_html_link, text)

    return text
