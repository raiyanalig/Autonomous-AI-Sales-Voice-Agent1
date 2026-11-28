"""Email normalization used for identity lookups and uniqueness."""

from __future__ import annotations

import unicodedata


def normalize_email(value: str) -> str:
    """Return a stable login key for an email address.

    NFKC normalization plus case folding prevents visually identical addresses
    from creating separate accounts. The original form is still stored for
    display, but every lookup and unique constraint uses this value.
    """
    return unicodedata.normalize("NFKC", value).strip().lower()
