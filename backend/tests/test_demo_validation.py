"""Tests for Pydantic request validation demonstration endpoint."""

from fastapi.testclient import TestClient


def test_demo_validate_accepts_valid_payload(client: TestClient) -> None:
    """Valid payload should pass Pydantic validation and return normalized fields."""
    response = client.post(
        "/api/v1/demo/validate",
        json={
            "name": "  Rahul  ",
            "email": "rahul@example.com",
            "age": 22,
            "company": "Acme Corp",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["valid"] is True
    assert payload["message"] == "Payload validated successfully."
    assert payload["validated_data"]["name"] == "Rahul"
    assert payload["validated_data"]["email"] == "rahul@example.com"
    assert payload["validated_data"]["age"] == 22
    assert payload["validated_data"]["company"] == "Acme Corp"
    assert payload["validated_data"]["role"] is None
    assert payload["request_id"] == response.headers.get("X-Request-ID")


def test_demo_validate_rejects_invalid_input(client: TestClient) -> None:
    """Invalid email, underage value, and missing name should return HTTP 422."""
    response = client.post(
        "/api/v1/demo/validate",
        json={
            "name": "A",
            "email": "not-an-email",
            "age": 12,
        },
    )

    assert response.status_code == 422
    payload = response.json()
    assert payload["error"] == "validation_error"
    assert payload["status_code"] == 422
    assert payload["path"] == "/api/v1/demo/validate"
    assert payload["request_id"] == response.headers.get("X-Request-ID")
    fields = {item["field"] for item in payload["details"]}
    assert {"body.name", "body.email", "body.age"}.issubset(fields)
