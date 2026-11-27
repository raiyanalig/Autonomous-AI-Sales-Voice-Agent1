"""Central router for API version 1.

Feature route modules are registered here, keeping endpoint wiring out of the
application entry point. Adding a v2 API means adding a sibling package and a
separate router; v1 remains untouched for existing clients.
"""

from fastapi import APIRouter

from app.api.v1.routes import health

api_router = APIRouter()

api_router.include_router(health.router, tags=["health"])
