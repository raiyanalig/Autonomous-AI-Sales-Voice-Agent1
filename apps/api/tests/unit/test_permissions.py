"""Unit tests for the role-to-permission matrix and membership safety rules.

The complete matrix is asserted here so an accidental permission widening is
visible in code review rather than silently shipped.
"""

import pytest

from app.core.permissions import ALL_PERMISSIONS, OrganizationRole, Permission
from app.core.rbac import (
    ROLE_PERMISSIONS,
    assignable_roles,
    can_manage_member,
    has_permission,
    permissions_for,
    role_at_least,
)


@pytest.mark.parametrize("role", list(OrganizationRole))
def test_every_role_is_defined_in_the_matrix(role: OrganizationRole) -> None:
    assert role in ROLE_PERMISSIONS


def test_owner_has_every_permission() -> None:
    assert permissions_for(OrganizationRole.OWNER) == ALL_PERMISSIONS


def test_owner_has_ownership_transfer() -> None:
    assert has_permission(OrganizationRole.OWNER, Permission.OWNERSHIP_TRANSFER)


def test_admin_has_all_permissions_except_ownership_transfer() -> None:
    expected = ALL_PERMISSIONS - {Permission.OWNERSHIP_TRANSFER}
    assert permissions_for(OrganizationRole.ADMIN) == expected
    assert not has_permission(OrganizationRole.ADMIN, Permission.OWNERSHIP_TRANSFER)


def test_manager_cannot_manage_members_or_settings() -> None:
    manager = OrganizationRole.MANAGER
    assert has_permission(manager, Permission.SALES_READ)
    assert has_permission(manager, Permission.SALES_UPDATE)
    assert has_permission(manager, Permission.SALES_ASSIGN)
    assert has_permission(manager, Permission.SALES_DELETE)
    assert has_permission(manager, Permission.CALLS_READ)
    assert has_permission(manager, Permission.CALLS_TAKEOVER)
    assert has_permission(manager, Permission.ANALYTICS_READ)
    assert has_permission(manager, Permission.MEMBERS_READ)
    assert not has_permission(manager, Permission.MEMBERS_CREATE)
    assert not has_permission(manager, Permission.MEMBERS_UPDATE)
    assert not has_permission(manager, Permission.MEMBERS_REMOVE)
    assert not has_permission(manager, Permission.MEMBERS_MANAGE_ROLES)
    assert not has_permission(manager, Permission.ORGANIZATION_UPDATE)
    assert not has_permission(manager, Permission.SETTINGS_MANAGE)
    assert not has_permission(manager, Permission.OWNERSHIP_TRANSFER)


def test_representative_has_least_privilege() -> None:
    representative = OrganizationRole.REPRESENTATIVE
    assert has_permission(representative, Permission.SALES_READ)
    assert has_permission(representative, Permission.SALES_UPDATE)
    assert not has_permission(representative, Permission.SALES_ASSIGN)
    assert not has_permission(representative, Permission.SALES_DELETE)
    assert has_permission(representative, Permission.CALLS_READ)
    assert has_permission(representative, Permission.CALLS_TAKEOVER)
    assert not has_permission(representative, Permission.MEMBERS_READ)
    assert not has_permission(representative, Permission.ANALYTICS_READ)
    assert not has_permission(representative, Permission.ORGANIZATION_UPDATE)
    assert not has_permission(representative, Permission.SETTINGS_MANAGE)


def test_unknown_role_grants_nothing() -> None:
    assert permissions_for("ghost") == frozenset()  # type: ignore[arg-type]


def test_role_ranking_is_transitive() -> None:
    assert role_at_least(OrganizationRole.OWNER, OrganizationRole.REPRESENTATIVE)
    assert role_at_least(OrganizationRole.ADMIN, OrganizationRole.MANAGER)
    assert role_at_least(OrganizationRole.MANAGER, OrganizationRole.REPRESENTATIVE)
    assert not role_at_least(OrganizationRole.MANAGER, OrganizationRole.ADMIN)


def test_assignable_roles_owner_can_assign_any() -> None:
    assert assignable_roles(OrganizationRole.OWNER) == frozenset(OrganizationRole)


def test_assignable_roles_admin_cannot_assign_owner() -> None:
    assert assignable_roles(OrganizationRole.ADMIN) == frozenset(
        {
            OrganizationRole.ADMIN,
            OrganizationRole.MANAGER,
            OrganizationRole.REPRESENTATIVE,
        }
    )


def test_assignable_roles_manager_and_representative_cannot_assign() -> None:
    assert assignable_roles(OrganizationRole.MANAGER) == frozenset()
    assert assignable_roles(OrganizationRole.REPRESENTATIVE) == frozenset()


@pytest.mark.parametrize("role", list(OrganizationRole))
def test_owner_can_manage_any_role(role: OrganizationRole) -> None:
    assert can_manage_member(OrganizationRole.OWNER, role) is True


def test_admin_can_manage_all_except_owner() -> None:
    assert can_manage_member(OrganizationRole.ADMIN, OrganizationRole.ADMIN)
    assert can_manage_member(OrganizationRole.ADMIN, OrganizationRole.MANAGER)
    assert can_manage_member(OrganizationRole.ADMIN, OrganizationRole.REPRESENTATIVE)
    assert not can_manage_member(OrganizationRole.ADMIN, OrganizationRole.OWNER)


@pytest.mark.parametrize("actor", [OrganizationRole.MANAGER, OrganizationRole.REPRESENTATIVE])
def test_non_managers_cannot_manage_any_member(actor: OrganizationRole) -> None:
    for target in OrganizationRole:
        assert can_manage_member(actor, target) is False
