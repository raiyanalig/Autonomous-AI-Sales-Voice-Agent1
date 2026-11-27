"""Tests for request ID generation, propagation and isolation."""

import asyncio
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.request_context import (
    get_request_id,
    reset_request_id,
    set_request_id,
)
from app.main import app

client = TestClient(app)


def _assert_uuid(value: str) -> None:
    uuid.UUID(value)


def test_new_request_generates_a_request_id() -> None:
    response = client.get("/")

    request_id = response.headers.get("X-Request-ID")
    assert request_id is not None
    _assert_uuid(request_id)


def test_response_always_contains_request_id_header() -> None:
    for path in ("/", "/api/v1/health/live", "/api/v1/health/ready"):
        response = client.get(path)
        assert "X-Request-ID" in response.headers


def test_valid_supplied_request_id_is_propagated() -> None:
    response = client.get("/", headers={"X-Request-ID": "client-req-0001"})

    assert response.headers["X-Request-ID"] == "client-req-0001"


@pytest.mark.parametrize(
    "candidate",
    [
        "short",
        "has spaces in it",
        "bad!id!chars",
        "x" * 65,
        "",
    ],
)
def test_invalid_request_id_is_replaced(candidate: str) -> None:
    response = client.get("/", headers={"X-Request-ID": candidate})

    request_id = response.headers["X-Request-ID"]
    assert request_id != candidate
    _assert_uuid(request_id)


def test_request_id_appears_in_error_response() -> None:
    request_id = "error-req-0042"

    response = client.get(
        "/api/v1/does-not-exist", headers={"X-Request-ID": request_id}
    )

    assert response.status_code == 404
    assert response.headers["X-Request-ID"] == request_id
    assert response.json()["error"]["request_id"] == request_id


def test_request_context_is_bound_and_reset() -> None:
    assert get_request_id() is None

    token = set_request_id("manual-req-0001")
    try:
        assert get_request_id() == "manual-req-0001"
    finally:
        reset_request_id(token)

    assert get_request_id() is None


def test_concurrent_requests_do_not_share_context() -> None:
    request_ids = [f"concurrent-{index:04d}" for index in range(10)]

    async def run_requests() -> list[str]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as async_client:
            responses = await asyncio.gather(
                *(
                    async_client.get("/", headers={"X-Request-ID": request_id})
                    for request_id in request_ids
                )
            )
        return [response.headers["x-request-id"] for response in responses]

    assert asyncio.run(run_requests()) == request_ids
