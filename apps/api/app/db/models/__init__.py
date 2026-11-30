"""Database models. Importing this package registers every table."""

from app.db.models.activity import Activity, ActivityType
from app.db.models.audit_event import AuditEvent
from app.db.models.auth_session import AuthSession
from app.db.models.company import Company
from app.db.models.contact import Contact, PreferredLanguage
from app.db.models.conversation_memory import ConversationMemory
from app.db.models.knowledge import DocumentStatus, KnowledgeChunk, KnowledgeDocument
from app.db.models.lead import (
    DEFAULT_PIPELINE_STAGES,
    STAGE_LABELS,
    Lead,
    LeadPriority,
    LeadSource,
    LeadStage,
)
from app.db.models.organization import Organization, OrganizationStatus
from app.db.models.organization_membership import MembershipStatus, OrganizationMembership
from app.db.models.organization_setting import OrganizationSetting
from app.db.models.sales_intelligence import (
    CallAnalysis,
    CallIntent,
    CallSentiment,
    LeadClassification,
    LeadScore,
)
from app.db.models.user import User

__all__ = [
    "Activity",
    "ActivityType",
    "AuditEvent",
    "AuthSession",
    "CallAnalysis",
    "CallIntent",
    "CallSentiment",
    "Company",
    "Contact",
    "ConversationMemory",
    "DEFAULT_PIPELINE_STAGES",
    "DocumentStatus",
    "KnowledgeChunk",
    "KnowledgeDocument",
    "Lead",
    "LeadClassification",
    "LeadPriority",
    "LeadScore",
    "LeadSource",
    "LeadStage",
    "MembershipStatus",
    "Organization",
    "OrganizationMembership",
    "OrganizationSetting",
    "OrganizationStatus",
    "PreferredLanguage",
    "STAGE_LABELS",
    "User",
]
