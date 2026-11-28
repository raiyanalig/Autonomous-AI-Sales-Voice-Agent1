"""Shared API dependencies."""

from app.api.deps.auth import AuthContext, get_auth_context
from app.api.deps.organization import (
    OrganizationContext,
    get_organization_context,
    require_permission,
)

__all__ = [
    "AuthContext",
    "OrganizationContext",
    "get_auth_context",
    "get_organization_context",
    "require_permission",
]
