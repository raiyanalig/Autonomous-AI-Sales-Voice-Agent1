"""Request ID correlation and safe HTTP request logging ASGI middleware."""

import re
import time
import uuid

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings
from app.core.logging import logger
from app.utils.request_context import reset_request_id, set_request_id

# Accept safe client-provided trace IDs; reject control chars / spaces / oversized headers.
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def resolve_request_id(raw_value: str | None) -> str:
    """Validate an incoming request ID or generate a new UUID4 identifier."""
    if raw_value and _REQUEST_ID_PATTERN.match(raw_value.strip()):
        return raw_value.strip()
    return str(uuid.uuid4())


class RequestIDMiddleware:
    """ASGI middleware that attaches a Request ID and logs request timing safely."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.header_name = settings.REQUEST_ID_HEADER.lower().encode("latin-1")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming_request_id: str | None = None
        for key, value in scope.get("headers", []):
            if key.lower() == self.header_name:
                incoming_request_id = value.decode("latin-1", errors="ignore")
                break

        request_id = resolve_request_id(incoming_request_id)
        scope.setdefault("state", {})["request_id"] = request_id
        token = set_request_id(request_id)

        method = scope.get("method", "UNKNOWN")
        path = scope.get("path", "/")
        start_time = time.perf_counter()
        status_code = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = MutableHeaders(scope=message)
                headers[settings.REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            duration_ms = (time.perf_counter() - start_time) * 1000
            # Log only safe metadata (never headers, auth tokens, query secrets, or bodies).
            logger.info(
                "HTTP %s %s -> %s (%.2f ms)",
                method,
                path,
                status_code,
                duration_ms,
            )
            reset_request_id(token)
