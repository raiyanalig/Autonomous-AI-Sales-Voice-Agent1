"""Deterministic, URL-safe organization slugs."""

from __future__ import annotations

import re
import secrets
import unicodedata

_NON_SLUG = re.compile(r"[^a-z0-9]+")


def slugify(value: str, *, max_length: int = 80) -> str:
    """Return a lower-case ASCII slug without a uniqueness suffix."""
    normalized = unicodedata.normalize("NFKD", value)
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = _NON_SLUG.sub("-", ascii_value).strip("-")
    return (slug or "workspace")[:max_length]


def unique_slug(value: str) -> str:
    """Return a slug with a short random suffix to avoid collisions."""
    return f"{slugify(value)}-{secrets.token_hex(4)}"
