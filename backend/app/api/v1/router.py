"""Central router for API v1 endpoints."""

from fastapi import APIRouter

from app.api.v1.endpoints.agent import router as agent_router
from app.api.v1.endpoints.appointments import router as appointments_router
from app.api.v1.endpoints.chat import router as chat_router
from app.api.v1.endpoints.crm import router as crm_router
from app.api.v1.endpoints.dashboard import router as dashboard_router
from app.api.v1.endpoints.demo import router as demo_router
from app.api.v1.endpoints.demo_customers import router as demo_customers_router
from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.knowledge import router as knowledge_router
from app.api.v1.endpoints.memory import router as memory_router
from app.api.v1.endpoints.voice import router as voice_router

v1_router = APIRouter()
v1_router.include_router(health_router)
v1_router.include_router(agent_router)
v1_router.include_router(voice_router)
v1_router.include_router(dashboard_router)
v1_router.include_router(chat_router)
v1_router.include_router(knowledge_router)
v1_router.include_router(memory_router)
v1_router.include_router(appointments_router)
v1_router.include_router(crm_router)
v1_router.include_router(demo_router)
v1_router.include_router(demo_customers_router)
