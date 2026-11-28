"""Authentication endpoints under ``/api/v1/auth``."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.auth import AuthContext, get_auth_context
from app.api.deps.rate_limit import (
    client_ip,
    current_request_id,
    enforce_rate_limit,
    get_rate_limiter,
    hashed_ip,
)
from app.api.v1.schemas.auth import (
    AuthResponse,
    CsrfResponse,
    LoginRequest,
    MembershipSummary,
    MeResponse,
    RegisterRequest,
    SelectOrganizationRequest,
    StatusResponse,
    UserResponse,
)
from app.core.config import get_settings
from app.core.errors import InvalidCredentialsError, InvalidRefreshTokenError
from app.core.rate_limit import RateLimiter
from app.core.security.cookies import (
    clear_auth_cookies,
    set_auth_cookies,
    set_csrf_cookie,
)
from app.core.security.csrf import require_csrf
from app.core.security.emails import normalize_email
from app.core.security.tokens import generate_csrf_token, sanitize_user_agent
from app.db.session import get_db_session
from app.services.auth_service import AuthResult, AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


def _auth_response(result: AuthResult) -> AuthResponse:
    return AuthResponse(
        access_token=result.access_token,
        expires_in=result.expires_in,
        user=UserResponse.model_validate(result.user),
        active_organization=result.active_organization,
        organizations=result.organizations,
        csrf_token=result.csrf_token,
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a user and create their first organization",
)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> AuthResponse:
    settings = get_settings()
    await enforce_rate_limit(
        limiter,
        scope="auth.register.ip",
        identifier=client_ip(request),
        limit=settings.auth_register_rate_limit,
        window_seconds=settings.auth_register_rate_window_seconds,
    )

    result = await AuthService(session, settings).register(
        full_name=payload.full_name,
        email=str(payload.email),
        password=payload.password,
        organization_name=payload.organization_name,
        user_agent=sanitize_user_agent(request.headers.get("user-agent")),
        ip_hash=hashed_ip(request),
        request_id=current_request_id(),
    )
    set_auth_cookies(
        response,
        refresh_token=result.refresh_token,
        csrf_token=result.csrf_token,
        settings=settings,
    )
    return _auth_response(result)


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Authenticate and start a rotating session",
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> AuthResponse:
    settings = get_settings()
    normalized_email = normalize_email(str(payload.email))

    await enforce_rate_limit(
        limiter,
        scope="auth.login.ip",
        identifier=client_ip(request),
        limit=settings.auth_login_ip_rate_limit,
        window_seconds=settings.auth_login_rate_window_seconds,
    )
    await enforce_rate_limit(
        limiter,
        scope="auth.login.identity",
        identifier=normalized_email,
        limit=settings.auth_login_rate_limit,
        window_seconds=settings.auth_login_rate_window_seconds,
    )

    result = await AuthService(session, settings).login(
        email=str(payload.email),
        password=payload.password,
        user_agent=sanitize_user_agent(request.headers.get("user-agent")),
        ip_hash=hashed_ip(request),
        request_id=current_request_id(),
    )
    if result is None:
        raise InvalidCredentialsError()

    set_auth_cookies(
        response,
        refresh_token=result.refresh_token,
        csrf_token=result.csrf_token,
        settings=settings,
    )
    return _auth_response(result)


@router.post(
    "/refresh",
    response_model=AuthResponse,
    summary="Rotate the refresh token and issue a new access token",
    dependencies=[Depends(require_csrf)],
)
async def refresh(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db_session),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> AuthResponse:
    settings = get_settings()
    await enforce_rate_limit(
        limiter,
        scope="auth.refresh.ip",
        identifier=client_ip(request),
        limit=settings.auth_refresh_rate_limit,
        window_seconds=settings.auth_refresh_rate_window_seconds,
    )

    result = await AuthService(session, settings).refresh(
        refresh_token=request.cookies.get(settings.refresh_cookie_name),
        user_agent=sanitize_user_agent(request.headers.get("user-agent")),
        ip_hash=hashed_ip(request),
        request_id=current_request_id(),
    )
    if result is None:
        raise InvalidRefreshTokenError()

    set_auth_cookies(
        response,
        refresh_token=result.refresh_token,
        csrf_token=result.csrf_token,
        settings=settings,
    )
    return _auth_response(result)


@router.post("/logout", response_model=StatusResponse, summary="Revoke the current session")
async def logout(
    response: Response,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_db_session),
) -> StatusResponse:
    await AuthService(session).logout(
        user_id=auth.user.id,
        session_id=auth.auth_session.id,
        request_id=current_request_id(),
    )
    clear_auth_cookies(response)
    return StatusResponse(status="ok")


@router.post(
    "/logout-all",
    response_model=StatusResponse,
    summary="Revoke every session for the current user",
)
async def logout_all(
    response: Response,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_db_session),
) -> StatusResponse:
    await AuthService(session).logout_all(
        user_id=auth.user.id,
        request_id=current_request_id(),
    )
    clear_auth_cookies(response)
    return StatusResponse(status="ok")


@router.get("/me", response_model=MeResponse, summary="Current identity and memberships")
async def me(
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_db_session),
) -> MeResponse:
    organizations, active = await AuthService(session).me(
        user=auth.user,
        active_organization_id=auth.claims.organization_id,
    )
    return MeResponse(
        user=UserResponse.model_validate(auth.user),
        active_organization=active,
        organizations=organizations,
    )


@router.get(
    "/me/organizations",
    response_model=list[MembershipSummary],
    summary="Organizations the current user may access",
)
async def my_organizations(
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_db_session),
) -> list[MembershipSummary]:
    organizations, _ = await AuthService(session).me(
        user=auth.user,
        active_organization_id=auth.claims.organization_id,
    )
    return organizations


@router.post(
    "/select-organization",
    response_model=AuthResponse,
    summary="Switch the active organization after verifying membership",
)
async def select_organization(
    payload: SelectOrganizationRequest,
    response: Response,
    auth: AuthContext = Depends(get_auth_context),
    session: AsyncSession = Depends(get_db_session),
) -> AuthResponse:
    result = await AuthService(session).select_organization(
        user=auth.user,
        session_id=auth.auth_session.id,
        organization_id=payload.organization_id,
        request_id=current_request_id(),
    )
    # The refresh token is unchanged, but the readable CSRF cookie is rotated.
    set_csrf_cookie(response, csrf_token=result.csrf_token)
    return _auth_response(result)


@router.post(
    "/csrf",
    response_model=CsrfResponse,
    summary="Issue a double-submit CSRF token",
)
async def csrf(response: Response) -> CsrfResponse:
    token = generate_csrf_token()
    set_csrf_cookie(response, csrf_token=token)
    return CsrfResponse(csrf_token=token)
