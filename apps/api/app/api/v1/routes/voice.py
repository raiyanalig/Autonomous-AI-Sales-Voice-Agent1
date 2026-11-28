"""Voice room endpoints.

The browser calls these endpoints with its normal access token. The backend
verifies the active organization membership and mints a LiveKit token scoped
to one randomly named room.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps.organization import OrganizationContext, require_permission
from app.api.v1.schemas.voice import VoiceStatusResponse, VoiceTokenResponse
from app.core.config import get_settings
from app.core.permissions import Permission
from app.services.voice_service import VoiceService

router = APIRouter(prefix="/voice", tags=["voice"])


@router.post(
    "/token",
    response_model=VoiceTokenResponse,
    summary="Create a short-lived room token for the browser voice test",
)
async def create_voice_token(
    context: OrganizationContext = Depends(require_permission(Permission.CALLS_TAKEOVER)),
) -> VoiceTokenResponse:
    result = VoiceService(get_settings()).create_token(
        user=context.auth.user,
        membership=context.membership,
    )
    return VoiceTokenResponse(
        token=result.token,
        url=result.url,
        room_name=result.room_name,
        identity=result.identity,
        expires_in=result.expires_in,
    )


@router.get(
    "/status",
    response_model=VoiceStatusResponse,
    summary="Report voice configuration and LiveKit server reachability",
)
async def get_voice_status(
    _: OrganizationContext = Depends(require_permission(Permission.CALLS_READ)),
) -> VoiceStatusResponse:
    status = await VoiceService(get_settings()).get_status()
    return VoiceStatusResponse(
        configured=status.configured,
        reachable=status.reachable,
        url=status.url,
        agent_name=status.agent_name,
        active_rooms=status.active_rooms,
    )
