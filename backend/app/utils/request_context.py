"""Request-scoped context storage using Python contextvars.

Allows the active Request ID to be accessed anywhere in the call stack
(routes, services, exception handlers, and log formatters) without passing
the Request object explicitly into every function.
"""

from contextvars import ContextVar, Token

_request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")


def get_request_id() -> str:
    """Return the current request's correlation ID, or '-' outside a request."""
    return _request_id_ctx.get()


def set_request_id(request_id: str) -> Token[str]:
    """Bind a request ID to the current async execution context."""
    return _request_id_ctx.set(request_id)


def reset_request_id(token: Token[str]) -> None:
    """Restore the previous request ID context after request completion."""
    _request_id_ctx.reset(token)
