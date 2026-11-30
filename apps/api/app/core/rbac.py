"""Role-to-permission matrix and membership safety rules.

The matrix is intentionally explicit. Adding a new permission requires deciding
which roles receive it, and the tests in ``tests/unit/test_permissions.py``
assert the complete matrix so an accidental widening is visible in review.
"""

from __future__ import annotations

from app.core.permissions import ALL_PERMISSIONS, OrganizationRole, Permission

# Higher rank means more authority inside one organization. Rank is used only
# for guard rails (for example "an admin cannot modify an owner"), never as the
# primary authorization decision.
ROLE_RANK: dict[OrganizationRole, int] = {
    OrganizationRole.REPRESENTATIVE: 10,
    OrganizationRole.MANAGER: 20,
    OrganizationRole.ADMIN: 30,
    OrganizationRole.OWNER: 40,
}

ROLE_PERMISSIONS: dict[OrganizationRole, frozenset[Permission]] = {
    OrganizationRole.OWNER: ALL_PERMISSIONS,
    OrganizationRole.ADMIN: ALL_PERMISSIONS - {Permission.OWNERSHIP_TRANSFER},
    OrganizationRole.MANAGER: frozenset(
        {
            Permission.ORGANIZATION_READ,
            Permission.MEMBERS_READ,
            Permission.SALES_READ,
            Permission.SALES_UPDATE,
            Permission.SALES_ASSIGN,
            Permission.SALES_DELETE,
            Permission.CALLS_READ,
            Permission.CALLS_TAKEOVER,
            Permission.KNOWLEDGE_READ,
            Permission.KNOWLEDGE_MANAGE,
            Permission.ANALYTICS_READ,
        }
    ),
    OrganizationRole.REPRESENTATIVE: frozenset(
        {
            Permission.ORGANIZATION_READ,
            Permission.SALES_READ,
            Permission.SALES_UPDATE,
            Permission.CALLS_READ,
            Permission.CALLS_TAKEOVER,
            Permission.KNOWLEDGE_READ,
        }
    ),
}


def permissions_for(role: OrganizationRole) -> frozenset[Permission]:
    """Return the permissions granted to a role."""
    return ROLE_PERMISSIONS.get(role, frozenset())


def has_permission(role: OrganizationRole, permission: Permission) -> bool:
    """Return True when the role includes the permission."""
    return permission in permissions_for(role)


def role_at_least(role: OrganizationRole, minimum: OrganizationRole) -> bool:
    """Return True when ``role`` ranks at or above ``minimum``."""
    return ROLE_RANK[role] >= ROLE_RANK[minimum]


def assignable_roles(actor_role: OrganizationRole) -> frozenset[OrganizationRole]:
    """Roles an actor may grant or revoke.

    Only an owner may create or manage another owner. Admins manage every
    non-owner role; managers and representatives cannot change roles at all.
    """
    if actor_role is OrganizationRole.OWNER:
        return frozenset(OrganizationRole)
    if actor_role is OrganizationRole.ADMIN:
        return frozenset(
            {
                OrganizationRole.ADMIN,
                OrganizationRole.MANAGER,
                OrganizationRole.REPRESENTATIVE,
            }
        )
    return frozenset()


def can_manage_member(actor_role: OrganizationRole, target_role: OrganizationRole) -> bool:
    """Return True when an actor may modify or remove a member with this role."""
    if actor_role is OrganizationRole.OWNER:
        return True
    if actor_role is OrganizationRole.ADMIN:
        return target_role is not OrganizationRole.OWNER
    return False
