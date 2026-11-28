"""Centralized exception handling and a standardized error envelope.

Every error response has the same shape::

    {
      "error": {
        "code": "RESOURCE_NOT_FOUND",
        "message": "The requested resource was not found.",
        "details": [],
        "request_id": "..."
      }
    }

Client-facing messages are deliberately generic. Internal detail (exception
messages, tracebacks, connection strings, paths) is written to structured logs
and never returned in a response body.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import ServiceError
from app.core.logging import API_LOGGER_NAME
from app.core.request_context import (
    REQUEST_ID_HEADER,
    generate_request_id,
    get_request_id,
)

logger = logging.getLogger(API_LOGGER_NAME)

_STATUS_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "RESOURCE_NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    415: "UNSUPPORTED_MEDIA_TYPE",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
}

_DEFAULT_MESSAGES = {
    400: "The request could not be processed.",
    401: "Authentication is required.",
    403: "You do not have permission to access this resource.",
    404: "The requested resource was not found.",
    405: "The request method is not supported for this resource.",
    409: "The request conflicts with the current state of the resource.",
    429: "Too many requests. Please try again later.",
}


class ErrorDetail(BaseModel):
    """A single field-level problem in a validation failure."""

    field: str | None = None
    message: str
    type: str | None = None


class ErrorBody(BaseModel):
    """The standardized error payload."""

    code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)
    request_id: str


class ErrorResponse(BaseModel):
    """Top-level error envelope returned by every failing request."""

    error: ErrorBody


def _request_id_for(request: Request) -> str:
    request_id = getattr(request.state, "request_id", None)
    if not request_id:
        request_id = get_request_id() or generate_request_id()
    return request_id


def _error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    request_id: str,
    details: list[ErrorDetail] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorBody(
            code=code,
            message=message,
            details=details or [],
            request_id=request_id,
        )
    )
    response_headers = dict(headers or {})
    response_headers[REQUEST_ID_HEADER] = request_id
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(),
        headers=response_headers,
    )


async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    """Handle deliberate HTTP errors without altering their status code."""
    request_id = _request_id_for(request)
    code = _STATUS_CODES.get(exc.status_code, "HTTP_ERROR")

    detail = exc.detail if isinstance(exc.detail, str) else ""
    if detail and detail != "Not Found":
        message = detail
    else:
        message = _DEFAULT_MESSAGES.get(exc.status_code, "The request could not be completed.")

    if exc.status_code >= 500:
        logger.error(
            "HTTP error response",
            extra={
                "event": "request.error",
                "method": request.method,
                "path": request.url.path,
                "status_code": exc.status_code,
            },
        )

    return _error_response(
        status_code=exc.status_code,
        code=code,
        message=message,
        request_id=request_id,
        headers=exc.headers,
    )


async def service_exception_handler(
    request: Request,
    exc: ServiceError,
) -> JSONResponse:
    """Convert a domain error into the standard error envelope."""
    if exc.status_code >= 500:
        logger.error(
            "Service error response",
            extra={
                "event": "request.error",
                "method": request.method,
                "path": request.url.path,
                "status_code": exc.status_code,
            },
        )

    headers = dict(exc.headers)
    if exc.status_code == 401 and "WWW-Authenticate" not in headers:
        headers["WWW-Authenticate"] = "Bearer"

    details = [
        ErrorDetail(
            field=item.get("field"),
            message=str(item.get("message", "Invalid value")),
            type=item.get("type"),
        )
        for item in exc.details
    ]

    response = _error_response(
        status_code=exc.status_code,
        code=_STATUS_CODES.get(exc.status_code, "HTTP_ERROR"),
        message=exc.message,
        request_id=_request_id_for(request),
        details=details,
        headers=headers,
    )
    if getattr(exc, "clear_cookies", False):
        from app.core.security.cookies import clear_auth_cookies

        clear_auth_cookies(response)
    return response


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Return field-level validation detail without echoing submitted values."""
    details = [
        ErrorDetail(
            field=".".join(str(part) for part in error.get("loc", ())) or "request",
            message=str(error.get("msg", "Invalid value")),
            type=error.get("type"),
        )
        for error in exc.errors()
    ]

    logger.info(
        "Request validation failed",
        extra={
            "event": "request.validation_failed",
            "method": request.method,
            "path": request.url.path,
            "status_code": 422,
        },
    )

    return _error_response(
        status_code=422,
        code="VALIDATION_ERROR",
        message="The request contains invalid fields.",
        request_id=_request_id_for(request),
        details=details,
    )


async def unhandled_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Log unexpected failures and return a generic error to the client."""
    logger.error(
        "Unhandled exception",
        extra={
            "event": "request.failed",
            "method": request.method,
            "path": request.url.path,
            "status_code": 500,
        },
        exc_info=exc,
    )

    return _error_response(
        status_code=500,
        code="INTERNAL_SERVER_ERROR",
        message="An unexpected error occurred. Please try again later.",
        request_id=_request_id_for(request),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach the centralized handlers to an application instance."""
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(ServiceError, service_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
