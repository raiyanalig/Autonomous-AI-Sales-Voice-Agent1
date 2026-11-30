"""Centralized permission names and organization roles.

Permissions are the only authorization unit used by routes. Role checks such as
``if user.role == "admin"`` are deliberately avoided: a role is a bundle of
permissions, and the bundle is defined once in :mod:`app.core.rbac`.
"""

from __future__ import annotations

from enum import StrEnum


class OrganizationRole(StrEnum):
    """Tenant-level role. Platform administration is a separate privilege."""

    OWNER = "owner"
    ADMIN = "admin"
    MANAGER = "manager"
    REPRESENTATIVE = "representative"


class Permission(StrEnum):
    """Fine-grained actions enforced by the backend."""

    ORGANIZATION_READ = "organization:read"
    ORGANIZATION_UPDATE = "organization:update"

    MEMBERS_READ = "members:read"
    MEMBERS_CREATE = "members:create"
    MEMBERS_UPDATE = "members:update"
    MEMBERS_REMOVE = "members:remove"
    MEMBERS_MANAGE_ROLES = "members:manage_roles"

    SALES_READ = "sales:read"
    SALES_UPDATE = "sales:update"
    SALES_ASSIGN = "sales:assign"
    SALES_DELETE = "sales:delete"
    CALLS_READ = "calls:read"
    CALLS_TAKEOVER = "calls:takeover"

    KNOWLEDGE_READ = "knowledge:read"
    KNOWLEDGE_MANAGE = "knowledge:manage"

    ANALYTICS_READ = "analytics:read"
    SETTINGS_MANAGE = "settings:manage"

    OWNERSHIP_TRANSFER = "ownership:transfer"


ALL_PERMISSIONS: frozenset[Permission] = frozenset(Permission)
