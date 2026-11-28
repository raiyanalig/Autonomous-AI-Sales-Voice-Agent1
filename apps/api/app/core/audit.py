"""Security audit event names.

Names are stable strings so downstream log/analytics pipelines can rely on
them. Metadata attached to an event must never contain passwords, raw refresh
tokens, cookies, signing keys or full request bodies.
"""

from __future__ import annotations

from enum import StrEnum


class AuditEventType(StrEnum):
    USER_REGISTERED = "user.registered"
    LOGIN_SUCCEEDED = "auth.login.succeeded"
    LOGIN_FAILED = "auth.login.failed"
    LOGOUT = "auth.logout"
    LOGOUT_ALL = "auth.logout_all"
    SESSION_REVOKED = "auth.session.revoked"
    SESSION_REPLAY_DETECTED = "auth.session.replay_detected"
    ORGANIZATION_SELECTED = "organization.selected"
    ORGANIZATION_CREATED = "organization.created"
    ORGANIZATION_UPDATED = "organization.updated"
    MEMBER_ADDED = "organization.member.added"
    MEMBER_ROLE_CHANGED = "organization.member.role_changed"
    MEMBER_SUSPENDED = "organization.member.suspended"
    MEMBER_REACTIVATED = "organization.member.reactivated"
    MEMBER_REMOVED = "organization.member.removed"
    OWNERSHIP_TRANSFERRED = "organization.ownership.transferred"
