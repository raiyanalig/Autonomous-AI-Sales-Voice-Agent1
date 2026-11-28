"""Double-submit CSRF protection for cookie-authenticated requests."""

from __future__ import annotations

import secrets

from fastapi import HTTPException, Request, status

from app.core.config import Settings, get_settings

CSRF_FAILED_MESSAGE = "The request could not be verified. Refresh the page and try again."


def _tokens_match(left: str | None, right: str | None) -> bool:
    if not left or not right:
        return False
    return secrets.compare_digest(left, right)


async def require_csrf(request: Request) -> None:
    """Reject a request whose header token does not match the CSRF cookie.

    Used only by endpoints authenticated through the refresh cookie. Bearer
    token requests are not vulnerable to classic CSRF because the browser does
    not attach the Authorization header automatically.
    """
    settings: Settings = get_settings()
    cookie_token = request.cookies.get(settings.csrf_cookie_name)
    header_token = request.headers.get(settings.csrf_header_name)

    if not _tokens_match(cookie_token, header_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=CSRF_FAILED_MESSAGE,
        )
