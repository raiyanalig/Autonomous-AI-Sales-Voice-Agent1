"""Voice token and status contracts."""

from pydantic import BaseModel


class VoiceTokenResponse(BaseModel):
    token: str
    url: str
    room_name: str
    identity: str
    expires_in: int


class VoiceStatusResponse(BaseModel):
    configured: bool
    reachable: bool
    url: str
    agent_name: str
    active_rooms: int | None
