"""End-to-end authentication, authorization and tenant-isolation tests.

These tests use the real FastAPI application against real PostgreSQL and Redis.
Each test gets a fresh application lifespan (fresh pools) and unique records.
"""

import asyncio
import os
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from redis.asyncio import Redis
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.db.models.organization import Organization
from app.db.models.organization_membership import OrganizationMembership
from app.db.models.user import User

pytestmark = pytest.mark.integration

API = "/api/v1"
PASSWORD = "CorrectHorseBattery9"


def _unique_email(prefix: str = "auth") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}@example.com"


def _clear_rate_limits() -> None:
    async def _run() -> None:
        client = Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
        try:
            keys = [key async for key in client.scan_iter("ratelimit:*")]
            if keys:
                await client.delete(*keys)
        finally:
            await client.aclose()

    asyncio.run(_run())


def _cleanup_emails(emails: list[str]) -> None:
    if not emails:
        return

    async def _run() -> None:
        engine = create_async_engine(os.environ["MIGRATION_DATABASE_URL"], poolclass=NullPool)
        try:
            async with engine.begin() as connection:
                user_ids = (
                    (await connection.execute(select(User.id).where(User.email.in_(emails))))
                    .scalars()
                    .all()
                )
                if not user_ids:
                    return
                organization_ids = (
                    (
                        await connection.execute(
                            select(OrganizationMembership.organization_id).where(
                                OrganizationMembership.user_id.in_(user_ids)
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                if organization_ids:
                    await connection.execute(
                        delete(Organization).where(Organization.id.in_(organization_ids))
                    )
                await connection.execute(delete(User).where(User.id.in_(user_ids)))
        finally:
            await engine.dispose()

    asyncio.run(_run())


def _audit_event_types(email: str) -> list[str]:
    async def _run() -> list[str]:
        engine = create_async_engine(os.environ["MIGRATION_DATABASE_URL"], poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                rows = await connection.execute(
                    text(
                        "SELECT a.event_type FROM audit_events a "
                        "JOIN users u ON u.id = a.actor_user_id "
                        "WHERE u.email = :email ORDER BY a.created_at"
                    ),
                    {"email": email},
                )
                return [row[0] for row in rows]
        finally:
            await engine.dispose()

    return asyncio.run(_run())


def _set_user_active(email: str, active: bool) -> None:
    async def _run() -> None:
        engine = create_async_engine(os.environ["MIGRATION_DATABASE_URL"], poolclass=NullPool)
        try:
            async with engine.begin() as connection:
                await connection.execute(
                    text("UPDATE users SET is_active = :active WHERE email = :email"),
                    {"active": active, "email": email},
                )
        finally:
            await engine.dispose()

    asyncio.run(_run())


@pytest.fixture(name="emails")
def emails_fixture() -> list[str]:
    return []


@pytest.fixture(autouse=True)
def clean_environment(emails: list[str]) -> Iterator[None]:
    _clear_rate_limits()
    yield
    _cleanup_emails(emails)


def _register(
    client: TestClient,
    *,
    email: str,
    organization_name: str = "Test Workspace",
    password: str = PASSWORD,
) -> dict[str, Any]:
    response = client.post(
        f"{API}/auth/register",
        json={
            "full_name": "Test User",
            "email": email,
            "password": password,
            "organization_name": organization_name,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _login(client: TestClient, *, email: str, password: str = PASSWORD):
    return client.post(f"{API}/auth/login", json={"email": email, "password": password})


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _csrf(client: TestClient) -> str:
    value = client.cookies.get("salespilot_csrf")
    assert value
    return value


def test_registration_creates_user_organization_and_session(
    api_client: TestClient, emails: list[str]
) -> None:
    email = _unique_email()
    emails.append(email)

    body = _register(api_client, email=email, organization_name="Acme Labs")

    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == email
    assert body["active_organization"]["role"] == "owner"
    assert body["active_organization"]["organization_name"] == "Acme Labs"
    assert len(body["organizations"]) == 1
    assert "password" not in str(body).lower()
    assert api_client.cookies.get("salespilot_refresh")

    me = api_client.get(f"{API}/auth/me", headers=_bearer(body["access_token"]))
    assert me.status_code == 200
    assert me.json()["user"]["email"] == email


def test_duplicate_email_is_rejected(api_client: TestClient, emails: list[str]) -> None:
    email = _unique_email()
    emails.append(email)
    _register(api_client, email=email)

    response = api_client.post(
        f"{API}/auth/register",
        json={
            "full_name": "Other User",
            "email": email,
            "password": PASSWORD,
            "organization_name": "Second Workspace",
        },
    )

    assert response.status_code == 409
    assert "already exists" in response.text.lower()


def test_weak_password_is_rejected(api_client: TestClient, emails: list[str]) -> None:
    email = _unique_email()
    emails.append(email)

    response = api_client.post(
        f"{API}/auth/register",
        json={
            "full_name": "Weak User",
            "email": email,
            "password": "short",
            "organization_name": "Weak Workspace",
        },
    )

    assert response.status_code == 422


def test_login_succeeds_and_invalid_credentials_are_generic(
    api_client: TestClient, emails: list[str]
) -> None:
    email = _unique_email()
    emails.append(email)
    _register(api_client, email=email)

    wrong = _login(api_client, email=email, password="WrongPassword123")
    unknown = _login(api_client, email=_unique_email("nobody"), password=PASSWORD)
    valid = _login(api_client, email=email)

    assert wrong.status_code == 401
    assert unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]
    assert valid.status_code == 200
    assert valid.json()["active_organization"]["role"] == "owner"


def test_inactive_account_cannot_log_in(api_client: TestClient, emails: list[str]) -> None:
    email = _unique_email()
    emails.append(email)
    _register(api_client, email=email)
    _set_user_active(email, False)

    response = _login(api_client, email=email)

    assert response.status_code == 401


def test_unauthenticated_requests_are_rejected(api_client: TestClient) -> None:
    assert api_client.get(f"{API}/auth/me").status_code == 401
    assert api_client.get(f"{API}/organizations/current").status_code == 401


def test_refresh_rotates_and_replay_revokes_the_family(
    api_client: TestClient, emails: list[str]
) -> None:
    email = _unique_email()
    emails.append(email)
    body = _register(api_client, email=email)
    first_refresh_cookie = api_client.cookies.get("salespilot_refresh")
    csrf = _csrf(api_client)

    rotated = api_client.post(f"{API}/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert rotated.status_code == 200
    assert rotated.json()["access_token"] != body["access_token"]
    second_refresh_cookie = api_client.cookies.get("salespilot_refresh")
    assert second_refresh_cookie != first_refresh_cookie

    # Replay the rotated (old) cookie. The family must be revoked.
    api_client.cookies.set("salespilot_refresh", first_refresh_cookie)
    api_client.cookies.set("salespilot_csrf", rotated.json()["csrf_token"])
    replay = api_client.post(
        f"{API}/auth/refresh",
        headers={"X-CSRF-Token": rotated.json()["csrf_token"]},
    )
    assert replay.status_code == 401

    # The newest token is now part of the revoked family. Log in again only to
    # obtain a valid CSRF cookie, then present the revoked refresh token.
    fresh = _login(api_client, email=email).json()
    api_client.cookies.set("salespilot_refresh", second_refresh_cookie)
    after_replay = api_client.post(
        f"{API}/auth/refresh", headers={"X-CSRF-Token": fresh["csrf_token"]}
    )
    assert after_replay.status_code == 401


def test_refresh_requires_csrf_header(api_client: TestClient, emails: list[str]) -> None:
    email = _unique_email()
    emails.append(email)
    _register(api_client, email=email)

    response = api_client.post(f"{API}/auth/refresh")

    assert response.status_code == 403


def test_logout_revokes_the_current_session(api_client: TestClient, emails: list[str]) -> None:
    email = _unique_email()
    emails.append(email)
    body = _register(api_client, email=email)
    token = body["access_token"]

    logout = api_client.post(f"{API}/auth/logout", headers=_bearer(token))
    assert logout.status_code == 200

    me = api_client.get(f"{API}/auth/me", headers=_bearer(token))
    assert me.status_code == 401


def test_logout_all_revokes_every_session(api_client: TestClient, emails: list[str]) -> None:
    email = _unique_email()
    emails.append(email)
    first = _register(api_client, email=email)
    second = _login(api_client, email=email).json()

    logout_all = api_client.post(f"{API}/auth/logout-all", headers=_bearer(second["access_token"]))
    assert logout_all.status_code == 200

    for token in (first["access_token"], second["access_token"]):
        assert api_client.get(f"{API}/auth/me", headers=_bearer(token)).status_code == 401


def test_organization_switch_requires_membership(api_client: TestClient, emails: list[str]) -> None:
    owner_email = _unique_email("owner")
    outsider_email = _unique_email("outsider")
    emails.extend([owner_email, outsider_email])
    owner = _register(api_client, email=owner_email, organization_name="Owner Org")
    outsider = _register(api_client, email=outsider_email, organization_name="Outsider Org")

    forbidden = api_client.post(
        f"{API}/auth/select-organization",
        headers=_bearer(owner["access_token"]),
        json={"organization_id": outsider["active_organization"]["organization_id"]},
    )
    assert forbidden.status_code == 403


def test_user_with_two_memberships_can_select_organization(
    api_client: TestClient, emails: list[str]
) -> None:
    invited_email = _unique_email("invited")
    owner_email = _unique_email("owner")
    emails.extend([invited_email, owner_email])
    _register(api_client, email=invited_email, organization_name="Invited Org")
    owner = _register(api_client, email=owner_email, organization_name="Host Org")
    host_org_id = owner["active_organization"]["organization_id"]

    added = api_client.post(
        f"{API}/organizations/current/members",
        headers=_bearer(owner["access_token"]),
        json={"email": invited_email, "role": "representative"},
    )
    assert added.status_code == 201, added.text

    login = _login(api_client, email=invited_email).json()
    assert len(login["organizations"]) == 2
    assert login["active_organization"] is None

    selected = api_client.post(
        f"{API}/auth/select-organization",
        headers=_bearer(login["access_token"]),
        json={"organization_id": host_org_id},
    )
    assert selected.status_code == 200
    assert selected.json()["active_organization"]["organization_id"] == host_org_id

    current = api_client.get(
        f"{API}/organizations/current",
        headers=_bearer(selected.json()["access_token"]),
    )
    assert current.status_code == 200
    assert current.json()["id"] == host_org_id


def test_role_permissions_are_enforced(api_client: TestClient, emails: list[str]) -> None:
    manager_email = _unique_email("manager")
    rep_email = _unique_email("rep")
    owner_email = _unique_email("owner")
    emails.extend([manager_email, rep_email, owner_email])

    _register(api_client, email=manager_email, organization_name="Manager Own Org")
    _register(api_client, email=rep_email, organization_name="Rep Own Org")
    owner = _register(api_client, email=owner_email, organization_name="RBAC Org")
    owner_token = owner["access_token"]
    org_id = owner["active_organization"]["organization_id"]

    for email, role in ((manager_email, "manager"), (rep_email, "representative")):
        response = api_client.post(
            f"{API}/organizations/current/members",
            headers=_bearer(owner_token),
            json={"email": email, "role": role},
        )
        assert response.status_code == 201, response.text

    manager_token = _select_for(api_client, manager_email, org_id)
    rep_token = _select_for(api_client, rep_email, org_id)

    # Manager may read members but not add them.
    assert (
        api_client.get(
            f"{API}/organizations/current/members", headers=_bearer(manager_token)
        ).status_code
        == 200
    )
    assert (
        api_client.post(
            f"{API}/organizations/current/members",
            headers=_bearer(manager_token),
            json={"email": _unique_email("x"), "role": "representative"},
        ).status_code
        == 403
    )

    # Representative cannot read members or update the organization.
    assert (
        api_client.get(
            f"{API}/organizations/current/members", headers=_bearer(rep_token)
        ).status_code
        == 403
    )
    assert (
        api_client.patch(
            f"{API}/organizations/current",
            headers=_bearer(rep_token),
            json={"name": "Renamed"},
        ).status_code
        == 403
    )


def _select_for(client: TestClient, email: str, organization_id: str) -> str:
    login = _login(client, email=email).json()
    selected = client.post(
        f"{API}/auth/select-organization",
        headers=_bearer(login["access_token"]),
        json={"organization_id": organization_id},
    )
    assert selected.status_code == 200, selected.text
    return selected.json()["access_token"]


def test_owner_can_update_organization_profile(api_client: TestClient, emails: list[str]) -> None:
    email = _unique_email()
    emails.append(email)
    body = _register(api_client, email=email, organization_name="Original Name")
    token = body["access_token"]

    updated = api_client.patch(
        f"{API}/organizations/current",
        headers=_bearer(token),
        json={"name": "Renamed Workspace"},
    )

    assert updated.status_code == 200
    assert updated.json()["name"] == "Renamed Workspace"
    assert updated.json()["updated_at"]

    current = api_client.get(f"{API}/organizations/current", headers=_bearer(token))
    assert current.json()["name"] == "Renamed Workspace"


def test_last_active_owner_cannot_be_removed(api_client: TestClient, emails: list[str]) -> None:
    email = _unique_email()
    emails.append(email)
    body = _register(api_client, email=email)
    token = body["access_token"]

    members = api_client.get(f"{API}/organizations/current/members", headers=_bearer(token)).json()
    owner_membership = members[0]["membership_id"]

    response = api_client.delete(
        f"{API}/organizations/current/members/{owner_membership}",
        headers=_bearer(token),
    )

    assert response.status_code == 409
    assert "owner" in response.text.lower()


def test_suspended_membership_loses_tenant_access(
    api_client: TestClient, emails: list[str]
) -> None:
    manager_email = _unique_email("suspended")
    owner_email = _unique_email("owner")
    emails.extend([manager_email, owner_email])
    _register(api_client, email=manager_email, organization_name="Suspended Own")
    owner = _register(api_client, email=owner_email, organization_name="Suspend Org")
    owner_token = owner["access_token"]
    org_id = owner["active_organization"]["organization_id"]

    added = api_client.post(
        f"{API}/organizations/current/members",
        headers=_bearer(owner_token),
        json={"email": manager_email, "role": "manager"},
    )
    assert added.status_code == 201
    manager_token = _select_for(api_client, manager_email, org_id)

    suspended = api_client.patch(
        f"{API}/organizations/current/members/{added.json()['membership_id']}",
        headers=_bearer(owner_token),
        json={"status": "suspended"},
    )
    assert suspended.status_code == 200

    denied = api_client.get(f"{API}/organizations/current", headers=_bearer(manager_token))
    assert denied.status_code == 403


def test_login_rate_limit_returns_429(api_client: TestClient, emails: list[str]) -> None:
    email = _unique_email("ratelimit")
    emails.append(email)
    _register(api_client, email=email)

    responses = [_login(api_client, email=email, password="WrongPassword123") for _ in range(6)]

    limited = responses[-1]
    assert limited.status_code == 429
    assert int(limited.headers["Retry-After"]) >= 1


def test_audit_events_are_recorded(api_client: TestClient, emails: list[str]) -> None:
    email = _unique_email("audit")
    emails.append(email)
    _register(api_client, email=email)
    _login(api_client, email=email)

    event_types = _audit_event_types(email)

    assert "user.registered" in event_types
    assert "organization.created" in event_types
    assert "auth.login.succeeded" in event_types
