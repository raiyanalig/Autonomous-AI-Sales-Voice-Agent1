"""Request-scoped context values.

The request ID is stored in a :class:`contextvars.ContextVar` so that any code
handling the request can read it without passing it through every function
signature. Context variables are isolated per task, so concurrent requests do
not observe each other's IDs.
"""

from __future__ import annotations

from contextvars import ContextVar, Token
from re import compile as compile_pattern
from uuid import uuid4

REQUEST_ID_HEADER = "X-Request-ID"

# Accept client-supplied IDs only when they are short, printable and free of
# characters that could break headers or logs. Anything else is replaced.
_REQUEST_ID_PATTERN = compile_pattern(r"^[A-Za-z0-9._:-]{8,64}$")

_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)


def generate_request_id() -> str:
    """Return a new UUID-based request identifier."""
    return str(uuid4())


def normalize_request_id(candidate: str | None) -> str:
    """Return the candidate when valid, otherwise a newly generated ID."""
    if candidate is not None:
        candidate = candidate.strip()
        if _REQUEST_ID_PATTERN.fullmatch(candidate):
            return candidate
    return generate_request_id()


def get_request_id() -> str | None:
    """Return the request ID bound to the current task, if any."""
    return _request_id.get()


def set_request_id(request_id: str) -> Token[str | None]:
    """Bind a request ID to the current task and return the reset token."""
    return _request_id.set(request_id)


def reset_request_id(token: Token[str | None]) -> None:
    """Restore the previous request ID after request processing."""
    _request_id.reset(token)
