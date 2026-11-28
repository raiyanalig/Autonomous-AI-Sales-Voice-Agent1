"""Voice room tokens and LiveKit server status.

Only this backend module knows the LiveKit API secret. The browser receives a
short-lived, room-scoped JWT; Next.js never signs tokens or sees credentials.
"""

from __future__ import annotations

import logging
import secrets
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlsplit, urlunsplit

from aiohttp import ClientTimeout
from livekit import api

from app.core.config import Settings
from app.core.errors import VoiceNotConfiguredError
from app.db.models.organization_membership import OrganizationMembership
from app.db.models.user import User

logger = logging.getLogger("salespilot.voice")


@dataclass(frozen=True)
class VoiceToken:
    token: str
    url: str
    room_name: str
    identity: str
    expires_in: int


@dataclass(frozen=True)
class VoiceStatus:
    configured: bool
    reachable: bool
    url: str
    agent_name: str
    active_rooms: int | None


class VoiceService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _credentials(self) -> tuple[str, str]:
        if not self._settings.livekit_configured:
            raise VoiceNotConfiguredError()
        return (
            self._settings.livekit_api_key.get_secret_value(),
            self._settings.livekit_api_secret.get_secret_value(),
        )

    def create_token(self, *, user: User, membership: OrganizationMembership) -> VoiceToken:
        """Mint a short-lived audio-only participant token for a new room.

        The room name is random and opaque, so knowing another organization's
        room name is neither predictable nor required. Explicit agent dispatch
        tells the registered voice worker to join this room when it is created.
        """
        api_key, api_secret = self._credentials()
        room_name = f"voice-{secrets.token_hex(16)}"
        identity = f"member-{membership.id}"
        expires_in = self._settings.livekit_token_ttl_seconds

        access_token = (
            api.AccessToken(api_key, api_secret)
            .with_identity(identity)
            .with_name(user.full_name)
            .with_ttl(timedelta(seconds=expires_in))
            .with_grants(
                api.VideoGrants(
                    room_join=True,
                    room=room_name,
                    can_publish=True,
                    can_subscribe=True,
                    can_publish_data=True,
                    can_publish_sources=[api.TrackSource.Name(api.TrackSource.MICROPHONE)],
                )
            )
            .with_room_config(
                api.RoomConfiguration(
                    agents=[api.RoomAgentDispatch(agent_name=self._settings.livekit_agent_name)]
                )
            )
        )

        logger.info(
            "voice.token.created",
            extra={
                "room_name": room_name,
                "user_id": str(user.id),
                "organization_id": str(membership.organization_id),
                "expires_in": expires_in,
            },
        )
        return VoiceToken(
            token=access_token.to_jwt(),
            url=self._settings.livekit_url,
            room_name=room_name,
            identity=identity,
            expires_in=expires_in,
        )

    async def get_status(self) -> VoiceStatus:
        """Return configuration and a best-effort server reachability check."""
        if not self._settings.livekit_configured:
            return VoiceStatus(
                configured=False,
                reachable=False,
                url=self._settings.livekit_url,
                agent_name=self._settings.livekit_agent_name,
                active_rooms=None,
            )

        api_key, api_secret = self._credentials()
        internal_url = self._settings.livekit_internal_url or self._settings.livekit_url
        try:
            async with api.LiveKitAPI(
                url=_http_url(internal_url),
                api_key=api_key,
                api_secret=api_secret,
                timeout=ClientTimeout(total=3.0),
            ) as client:
                rooms = await client.room.list_rooms(api.ListRoomsRequest())
        except Exception:
            logger.warning("voice.status.unreachable", exc_info=True)
            return VoiceStatus(
                configured=True,
                reachable=False,
                url=self._settings.livekit_url,
                agent_name=self._settings.livekit_agent_name,
                active_rooms=None,
            )

        return VoiceStatus(
            configured=True,
            reachable=True,
            url=self._settings.livekit_url,
            agent_name=self._settings.livekit_agent_name,
            active_rooms=len(rooms.rooms),
        )


def _http_url(url: str) -> str:
    """Convert a public WebSocket URL to the HTTP endpoint used by LiveKitAPI."""
    parts = urlsplit(url)
    scheme = {"ws": "http", "wss": "https"}.get(parts.scheme, parts.scheme)
    return urlunsplit((scheme, parts.netloc, parts.path, "", ""))
