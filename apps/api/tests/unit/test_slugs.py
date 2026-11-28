"""Unit tests for organization slug generation."""

from app.core.slugs import slugify, unique_slug


def test_slugify_basic() -> None:
    assert slugify("Acme Corp") == "acme-corp"


def test_slugify_lowercases_and_strips() -> None:
    assert slugify("  Acme  Corp  ") == "acme-corp"


def test_slugify_handles_special_characters() -> None:
    assert slugify("Acme & Co, LLC!") == "acme-co-llc"


def test_slugify_handles_unicode() -> None:
    assert slugify("Café Zürich") == "cafe-zurich"


def test_slugify_empty_falls_back_to_workspace() -> None:
    assert slugify("!!!") == "workspace"


def test_slugify_respects_max_length() -> None:
    assert len(slugify("a" * 200)) <= 80


def test_unique_slug_adds_random_suffix() -> None:
    first = unique_slug("Acme Corp")
    second = unique_slug("Acme Corp")

    assert first.startswith("acme-corp-")
    assert first != second
