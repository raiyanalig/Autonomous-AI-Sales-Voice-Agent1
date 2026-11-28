"""Unit tests for email normalization."""

from app.core.security.emails import normalize_email


def test_email_is_lowercased() -> None:
    assert normalize_email("User@Example.com") == "user@example.com"


def test_email_is_stripped() -> None:
    assert normalize_email("  user@example.com  ") == "user@example.com"


def test_email_is_nfkc_normalized() -> None:
    # Full-width Latin letters normalize to ASCII under NFKC.
    assert normalize_email("ｕｓｅｒ＠ｅｘａｍｐｌｅ．ｃｏｍ") == "user@example.com"


def test_email_with_plus_address_is_preserved() -> None:
    # Plus addressing is a legitimate distinct identity; we do not strip it.
    assert normalize_email("user+tag@example.com") == "user+tag@example.com"
