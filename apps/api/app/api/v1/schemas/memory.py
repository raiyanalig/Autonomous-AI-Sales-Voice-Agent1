"""Request/response contracts for durable conversation memory (Phase 9)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class MemoryLoadResponse(BaseModel):
    summary: str
    facts: dict[str, Any]
    language: str
    present: bool


class MemorySaveRequest(BaseModel):
    summary: str = Field(default="", max_length=8000)
    facts: dict[str, Any] | None = None
    language: str = Field(default="en", max_length=16)
    retain: bool = False
    ttl_days: int | None = Field(default=None, ge=1, le=3650)
