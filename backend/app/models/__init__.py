"""SQLAlchemy ORM model registry.

Importing this module registers all 11 tables on `Base.metadata` so Alembic
migrations and tests discover every model reliably.
"""

from app.database.base import Base
from app.models.appointment import Appointment
from app.models.audit_log import AuditLog
from app.models.call_summary import CallSummary
from app.models.conversation import Conversation
from app.models.customer import Customer
from app.models.customer_memory import CustomerMemoryFact, CustomerMemoryPreference
from app.models.document_chunk import DocumentChunk
from app.models.enums import (
    AppointmentStatus,
    ConversationChannel,
    ConversationStatus,
    DocumentProcessingStatus,
    LeadStatus,
    MemoryConsentStatus,
    MemorySourceType,
    MemoryStatus,
    MessageRole,
    SubscriptionStatus,
    UserRole,
)
from app.models.knowledge_document import KnowledgeDocument
from app.models.lead import Lead
from app.models.message import Message
from app.models.tenant import Tenant
from app.models.user import User

__all__ = [
    "Appointment",
    "AppointmentStatus",
    "AuditLog",
    "Base",
    "CallSummary",
    "Conversation",
    "ConversationChannel",
    "ConversationStatus",
    "Customer",
    "CustomerMemoryFact",
    "CustomerMemoryPreference",
    "DocumentChunk",
    "DocumentProcessingStatus",
    "KnowledgeDocument",
    "Lead",
    "LeadStatus",
    "MemoryConsentStatus",
    "MemorySourceType",
    "MemoryStatus",
    "Message",
    "MessageRole",
    "SubscriptionStatus",
    "Tenant",
    "User",
    "UserRole",
]
