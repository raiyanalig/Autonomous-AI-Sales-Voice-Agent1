"""Unit tests for the standardized error schema."""

import pytest
from pydantic import ValidationError

from app.core.exceptions import ErrorBody, ErrorDetail, ErrorResponse


def test_error_response_defaults_details_to_an_empty_list() -> None:
    response = ErrorResponse(
        error=ErrorBody(
            code="RESOURCE_NOT_FOUND",
            message="The requested resource was not found.",
            request_id="req-0001",
        )
    )

    assert response.model_dump() == {
        "error": {
            "code": "RESOURCE_NOT_FOUND",
            "message": "The requested resource was not found.",
            "details": [],
            "request_id": "req-0001",
        }
    }


def test_error_detail_serializes_field_message_and_type() -> None:
    detail = ErrorDetail(field="body.email", message="Invalid value", type="value_error")

    assert detail.model_dump() == {
        "field": "body.email",
        "message": "Invalid value",
        "type": "value_error",
    }


def test_request_id_is_required() -> None:
    with pytest.raises(ValidationError):
        ErrorBody(code="INTERNAL_SERVER_ERROR", message="Failed")
