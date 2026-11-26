"""Global exception handlers for consistent, production-safe JSON error responses."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.ai.exceptions import LLMProviderError
from app.core.config import settings
from app.core.logging import logger
from app.database.session import DatabaseConfigurationError
from app.schemas.common import ErrorResponse
from app.utils.request_context import get_request_id, reset_request_id, set_request_id
from app.voice.exceptions import VoiceServiceError


def _sanitize_validation_errors(errors: list[dict]) -> list[dict]:
    """Return safe, concise validation error descriptors without raw internal inputs."""
    sanitized = []
    for err in errors:
        sanitized.append(
            {
                "field": ".".join(str(part) for part in err.get("loc", [])),
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type", "value_error"),
            }
        )
    return sanitized


def register_exception_handlers(app: FastAPI) -> None:
    """Attach standardized exception handlers to the FastAPI application."""

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or get_request_id()
        logger.warning(
            "HTTPException on %s %s: %s (status=%s)",
            request.method,
            request.url.path,
            exc.detail,
            exc.status_code,
        )
        payload = ErrorResponse(
            error="http_error",
            message=str(exc.detail),
            status_code=exc.status_code,
            path=request.url.path,
            request_id=request_id,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(),
            headers={settings.REQUEST_ID_HEADER: request_id},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or get_request_id()
        sanitized_errors = _sanitize_validation_errors(list(exc.errors()))
        logger.warning(
            "Validation error on %s %s: %s",
            request.method,
            request.url.path,
            sanitized_errors,
        )
        payload = ErrorResponse(
            error="validation_error",
            message="Request validation failed.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            path=request.url.path,
            request_id=request_id,
            details=sanitized_errors,
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=payload.model_dump(),
            headers={settings.REQUEST_ID_HEADER: request_id},
        )

    @app.exception_handler(DatabaseConfigurationError)
    async def database_config_exception_handler(
        request: Request, exc: DatabaseConfigurationError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or get_request_id()
        logger.error("Database configuration error on %s %s: %s", request.method, request.url.path, str(exc))
        payload = ErrorResponse(
            error="database_not_configured",
            message="Database connection is not configured.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            path=request.url.path,
            request_id=request_id,
        )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=payload.model_dump(),
            headers={settings.REQUEST_ID_HEADER: request_id},
        )

    @app.exception_handler(IntegrityError)
    async def sqlalchemy_integrity_exception_handler(
        request: Request, exc: IntegrityError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or get_request_id()
        logger.warning("Database integrity conflict on %s %s", request.method, request.url.path)
        payload = ErrorResponse(
            error="conflict_error",
            message="The operation conflicts with an existing database constraint or record.",
            status_code=status.HTTP_409_CONFLICT,
            path=request.url.path,
            request_id=request_id,
        )
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=payload.model_dump(),
            headers={settings.REQUEST_ID_HEADER: request_id},
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(
        request: Request, exc: SQLAlchemyError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or get_request_id()
        logger.exception("Database error on %s %s (%s)", request.method, request.url.path, type(exc).__name__)
        payload = ErrorResponse(
            error="database_error",
            message="A database error occurred while processing the request.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            path=request.url.path,
            request_id=request_id,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=payload.model_dump(),
            headers={settings.REQUEST_ID_HEADER: request_id},
        )

    @app.exception_handler(LLMProviderError)
    async def llm_provider_exception_handler(
        request: Request, exc: LLMProviderError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or get_request_id()
        logger.warning(
            "LLMProviderError on %s %s (code=%s, provider=%s, conv=%s)",
            request.method,
            request.url.path,
            exc.error_code,
            exc.provider,
            exc.conversation_id,
        )
        details = {"retryable": exc.retryable}
        if exc.conversation_id:
            details["conversation_id"] = exc.conversation_id
        payload = ErrorResponse(
            error=exc.error_code,
            message=exc.message,
            status_code=exc.status_code,
            path=request.url.path,
            request_id=request_id,
            details=details,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(),
            headers={settings.REQUEST_ID_HEADER: request_id},
        )

    @app.exception_handler(VoiceServiceError)
    async def voice_service_exception_handler(
        request: Request, exc: VoiceServiceError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or get_request_id()
        logger.warning(
            "VoiceServiceError on %s %s (stage=%s, code=%s, provider=%s)",
            request.method,
            request.url.path,
            exc.stage,
            exc.error_code,
            exc.provider,
        )
        details: dict = {
            "stage": exc.stage,
            "retryable": exc.retryable,
        }
        if exc.provider:
            details["provider"] = exc.provider
        if exc.conversation_id:
            details["conversation_id"] = exc.conversation_id
        payload = ErrorResponse(
            error=exc.error_code,
            message=exc.message,
            status_code=exc.status_code,
            path=request.url.path,
            request_id=request_id,
            details=details,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(),
            headers={settings.REQUEST_ID_HEADER: request_id},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        # ServerErrorMiddleware runs outside RequestIDMiddleware, so restore request_id
        # from request.state for both error logging and the X-Request-ID response header.
        request_id = getattr(request.state, "request_id", None) or get_request_id()
        token = set_request_id(request_id)
        try:
            logger.exception(
                "Unhandled exception on %s %s (%s)",
                request.method,
                request.url.path,
                type(exc).__name__,
            )
        finally:
            reset_request_id(token)

        # Never leak stack traces or internal exception text to production clients.
        details = (
            {"exception_type": type(exc).__name__}
            if settings.DEBUG and settings.ENVIRONMENT != "production"
            else None
        )
        payload = ErrorResponse(
            error="internal_server_error",
            message="An unexpected internal server error occurred.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            path=request.url.path,
            request_id=request_id,
            details=details,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=payload.model_dump(),
            headers={settings.REQUEST_ID_HEADER: request_id},
        )
