"""Central router for API version 1.

Feature route modules are registered here, keeping endpoint wiring out of the
application entry point. Adding a v2 API means adding a sibling package and a
separate router; v1 remains untouched for existing clients.
"""

from fastapi import APIRouter

from app.api.v1.routes import (
    auth,
    companies,
    contacts,
    crm,
    health,
    knowledge,
    leads,
    memory,
    organizations,
    sales_intelligence,
    voice,
)

api_router = APIRouter()

api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router)
api_router.include_router(organizations.router)
api_router.include_router(companies.router)
api_router.include_router(contacts.router)
api_router.include_router(leads.router)
api_router.include_router(sales_intelligence.router)
api_router.include_router(crm.router)
api_router.include_router(voice.router)
api_router.include_router(knowledge.router)
api_router.include_router(memory.router)
