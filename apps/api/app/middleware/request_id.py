"""ASGI middleware that assigns, propagates and logs a request ID.

Implemented as pure ASGI middleware rather than ``BaseHTTPMiddleware`` so that
context variables propagate correctly and no request body is buffered or read.
Request bodies, query strings, ``Authorization`` and ``Cookie`` headers are
never logged.
"""

from __future__ import annotations

import logging
import time

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import API_LOGGER_NAME
from app.core.request_context import (
    REQUEST_ID_HEADER,
    normalize_request_id,
    reset_request_id,
    set_request_id,
)

logger = logging.getLogger(API_LOGGER_NAME)


class RequestIDMiddleware:
    """Bind a request ID to the request context and echo it in the response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        request_id = normalize_request_id(headers.get(REQUEST_ID_HEADER))

        token = set_request_id(request_id)
        scope.setdefault("state", {})["request_id"] = request_id

        method = scope.get("method", "")
        path = scope.get("path", "")
        started_at = time.perf_counter()
        status_code = 500

        logger.info(
            "Request started",
            extra={"event": "request.started", "method": method, "path": path},
        )

        async def send_with_request_id(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                response_headers = MutableHeaders(scope=message)
                if REQUEST_ID_HEADER not in response_headers:
                    response_headers[REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
            logger.info(
                "Request completed",
                extra={
                    "event": "request.completed",
                    "method": method,
                    "path": path,
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                },
            )
            reset_request_id(token)
