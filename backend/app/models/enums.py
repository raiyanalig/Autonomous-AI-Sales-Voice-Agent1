"""Domain enum definitions shared across SQLAlchemy models and Pydantic schemas."""

from enum import StrEnum


class SubscriptionStatus(StrEnum):
    """Subscription billing lifecycle states for a tenant organization."""

    TRIAL = "TRIAL"
    ACTIVE = "ACTIVE"
    PAST_DUE = "PAST_DUE"
    CANCELLED = "CANCELLED"


class UserRole(StrEnum):
    """Role-based access control levels within a tenant organization."""

    OWNER = "OWNER"
    ADMIN = "ADMIN"
    SALES_AGENT = "SALES_AGENT"
    VIEWER = "VIEWER"


class ConversationChannel(StrEnum):
    """Supported customer communication channels."""

    WEB = "WEB"
    VOICE = "VOICE"
    TELEPHONE = "TELEPHONE"


class ConversationStatus(StrEnum):
    """Lifecycle states for a sales conversation session."""

    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class MessageRole(StrEnum):
    """Originator role of an individual message within a conversation."""

    USER = "USER"
    ASSISTANT = "ASSISTANT"
    SYSTEM = "SYSTEM"
    TOOL = "TOOL"


class LeadStatus(StrEnum):
    """Sales qualification stages for a lead."""

    HOT = "HOT"
    WARM = "WARM"
    COLD = "COLD"
    CONVERTED = "CONVERTED"
    LOST = "LOST"


class AppointmentStatus(StrEnum):
    """Lifecycle states for a scheduled customer appointment."""

    SCHEDULED = "SCHEDULED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class DocumentProcessingStatus(StrEnum):
    """Ingestion pipeline status for uploaded knowledge base documents."""

    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class MemorySourceType(StrEnum):
    """How a customer memory fact was obtained."""

    EXPLICIT = "explicit"
    EXTRACTED = "extracted"


class MemoryStatus(StrEnum):
    """Lifecycle state of a customer memory fact version."""

    ACTIVE = "active"
    SUPERSEDED = "superseded"
    DELETED = "deleted"


class MemoryConsentStatus(StrEnum):
    """Explicit customer consent status for long-term memory storage and recall."""

    UNKNOWN = "unknown"
    GRANTED = "granted"
    DENIED = "denied"
    OPTED_OUT = "opted_out"
