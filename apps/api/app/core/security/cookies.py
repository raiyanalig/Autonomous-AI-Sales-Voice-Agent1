"""Browser cookie helpers for the refresh token and CSRF token.

The refresh token cookie is HttpOnly, so JavaScript cannot read it. The CSRF
cookie is intentionally readable: the browser client echoes it in a header,
which is the double-submit pattern.
"""

from __future__ import annotations

from fastapi import Response

from app.core.config import Settings, get_settings


def _max_age(settings: Settings) -> int:
    return settings.refresh_token_expire_days * 24 * 60 * 60


def set_auth_cookies(
    response: Response,
    *,
    refresh_token: str,
    csrf_token: str,
    settings: Settings | None = None,
) -> None:
    resolved = settings or get_settings()
    max_age = _max_age(resolved)

    response.set_cookie(
        key=resolved.refresh_cookie_name,
        value=refresh_token,
        max_age=max_age,
        httponly=True,
        secure=resolved.refresh_cookie_secure,
        samesite=resolved.refresh_cookie_samesite,
        path=resolved.refresh_cookie_path,
    )
    response.set_cookie(
        key=resolved.csrf_cookie_name,
        value=csrf_token,
        max_age=max_age,
        httponly=False,
        secure=resolved.refresh_cookie_secure,
        samesite="lax",
        path="/",
    )


def set_csrf_cookie(
    response: Response,
    *,
    csrf_token: str,
    settings: Settings | None = None,
) -> None:
    """Refresh only the readable CSRF cookie (used after organization switch)."""
    resolved = settings or get_settings()
    response.set_cookie(
        key=resolved.csrf_cookie_name,
        value=csrf_token,
        max_age=_max_age(resolved),
        httponly=False,
        secure=resolved.refresh_cookie_secure,
        samesite="lax",
        path="/",
    )


def clear_auth_cookies(response: Response, settings: Settings | None = None) -> None:
    resolved = settings or get_settings()
    response.delete_cookie(
        key=resolved.refresh_cookie_name,
        path=resolved.refresh_cookie_path,
        secure=resolved.refresh_cookie_secure,
        samesite=resolved.refresh_cookie_samesite,
    )
    response.delete_cookie(
        key=resolved.csrf_cookie_name,
        path="/",
        secure=resolved.refresh_cookie_secure,
        samesite="lax",
    )
