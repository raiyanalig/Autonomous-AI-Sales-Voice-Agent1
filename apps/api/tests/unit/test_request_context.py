"""Unit tests for request ID generation, validation and context storage."""

import asyncio
import uuid

import pytest

from app.core.request_context import (
    generate_request_id,
    get_request_id,
    normalize_request_id,
    reset_request_id,
    set_request_id,
)


def test_generate_returns_a_uuid() -> None:
    uuid.UUID(generate_request_id())


@pytest.mark.parametrize(
    "candidate",
    [
        "client-req-1234",
        "abcdefgh",
        "a" * 64,
        "abc.DEF_123:xyz",
        str(uuid.uuid4()),
    ],
)
def test_valid_request_ids_are_preserved(candidate: str) -> None:
    assert normalize_request_id(candidate) == candidate


@pytest.mark.parametrize(
    "candidate",
    [
        None,
        "",
        "short",
        "x" * 65,
        "has spaces in it",
        "bad!id!chars",
        "line\nbreak",
        "   ",
    ],
)
def test_invalid_request_ids_are_replaced(candidate: str | None) -> None:
    result = normalize_request_id(candidate)

    assert result != candidate
    uuid.UUID(result)


def test_context_is_set_and_reset() -> None:
    assert get_request_id() is None

    token = set_request_id("ctx-test-0001")
    try:
        assert get_request_id() == "ctx-test-0001"
    finally:
        reset_request_id(token)

    assert get_request_id() is None


def test_nested_context_restores_previous_value() -> None:
    outer_token = set_request_id("outer-req-0001")
    inner_token = set_request_id("inner-req-0002")
    try:
        assert get_request_id() == "inner-req-0002"
    finally:
        reset_request_id(inner_token)

    try:
        assert get_request_id() == "outer-req-0001"
    finally:
        reset_request_id(outer_token)


def test_concurrent_tasks_do_not_share_context() -> None:
    async def worker(value: str, delay: float) -> str | None:
        token = set_request_id(value)
        try:
            await asyncio.sleep(delay)
            return get_request_id()
        finally:
            reset_request_id(token)

    async def run() -> list[str | None]:
        return await asyncio.gather(
            worker("first-0001", 0.02),
            worker("second-0002", 0),
        )

    assert asyncio.run(run()) == ["first-0001", "second-0002"]
