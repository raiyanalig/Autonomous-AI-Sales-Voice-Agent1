"""CRM API integration tests with real PostgreSQL, RLS and authentication."""

import asyncio
import os
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from redis.asyncio import Redis
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.db.models.organization import Organization
from app.db.models.organization_membership import OrganizationMembership
from app.db.models.user import User

pytestmark = pytest.mark.integration

API = "/api/v1"
PASSWORD = "CorrectHorseBattery9"


def _email(prefix: str) -> str:
    return f"crm-{prefix}-{uuid.uuid4().hex[:10]}@example.com"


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


def _cleanup(emails: list[str]) -> None:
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


@pytest.fixture(autouse=True)
def clean_environment(emails: list[str]) -> Iterator[None]:
    _clear_rate_limits()
    yield
    _cleanup(emails)


@pytest.fixture(name="emails")
def emails_fixture() -> list[str]:
    return []


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(
    client: TestClient, *, email: str, organization_name: str, full_name: str
) -> dict[str, Any]:
    response = client.post(
        f"{API}/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": PASSWORD,
            "organization_name": organization_name,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _login(client: TestClient, email: str) -> dict[str, Any]:
    response = client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return response.json()


def _select(client: TestClient, email: str, organization_id: str) -> str:
    login = _login(client, email)
    response = client.post(
        f"{API}/auth/select-organization",
        headers=_bearer(login["access_token"]),
        json={"organization_id": organization_id},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _add_member(client: TestClient, *, owner_token: str, email: str, role: str) -> dict[str, Any]:
    response = client.post(
        f"{API}/organizations/current/members",
        headers=_bearer(owner_token),
        json={"email": email, "role": role},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_company(client: TestClient, token: str, name: str = "Acme Logistics") -> dict:
    response = client.post(
        f"{API}/companies",
        headers=_bearer(token),
        json={"name": name, "website": "https://acme.example.com", "industry": "Logistics"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_contact(
    client: TestClient,
    token: str,
    *,
    company_id: str | None = None,
    email: str | None = None,
) -> dict:
    response = client.post(
        f"{API}/contacts",
        headers=_bearer(token),
        json={
            "full_name": "Priya Sharma",
            "email": email or "priya@acme.example.com",
            "phone": "+91 98765 43210",
            "job_title": "Operations Director",
            "company_id": company_id,
            "preferred_language": "hindi",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_lead(
    client: TestClient,
    token: str,
    *,
    contact_id: str,
    company_id: str | None = None,
    title: str = "Acme analytics demo",
    estimated_value: float = 12000,
    assigned_membership_id: str | None = None,
) -> dict:
    response = client.post(
        f"{API}/leads",
        headers=_bearer(token),
        json={
            "contact_id": contact_id,
            "company_id": company_id,
            "title": title,
            "source": "website",
            "priority": "high",
            "estimated_value": estimated_value,
            "assigned_membership_id": assigned_membership_id,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _owner(client: TestClient, emails: list[str]) -> dict[str, Any]:
    email = _email("owner")
    emails.append(email)
    body = _register(client, email=email, organization_name="CRM Test Org", full_name="CRM Owner")
    body["email"] = email
    body["organization_id"] = body["active_organization"]["organization_id"]
    return body


# --------------------------------------------------------------------- companies
def test_company_crud_and_search(api_client: TestClient, emails: list[str]) -> None:
    owner = _owner(api_client, emails)
    token = owner["access_token"]

    acme = _create_company(api_client, token, "Acme Logistics")
    _create_company(api_client, token, "Bright Retail")
    _create_company(api_client, token, "Acme Manufacturing")

    listed = api_client.get(f"{API}/companies", headers=_bearer(token), params={"q": "Acme"})
    page = listed.json()
    assert listed.status_code == 200
    assert page["total"] == 2
    assert all("Acme" in item["name"] for item in page["items"])

    one = api_client.get(f"{API}/companies", headers=_bearer(token), params={"limit": 1}).json()
    assert len(one["items"]) == 1
    assert one["total"] == 3

    updated = api_client.patch(
        f"{API}/companies/{acme['id']}",
        headers=_bearer(token),
        json={"industry": "Freight"},
    )
    assert updated.status_code == 200
    assert updated.json()["industry"] == "Freight"

    deleted = api_client.delete(f"{API}/companies/{acme['id']}", headers=_bearer(token))
    assert deleted.status_code == 204
    assert (
        api_client.get(f"{API}/companies/{acme['id']}", headers=_bearer(token)).status_code == 404
    )


# ---------------------------------------------------------------------- contacts
def test_contact_crud_and_company_link(api_client: TestClient, emails: list[str]) -> None:
    owner = _owner(api_client, emails)
    token = owner["access_token"]
    company = _create_company(api_client, token)

    contact = _create_contact(api_client, token, company_id=company["id"])

    assert contact["preferred_language"] == "hindi"
    assert contact["company_name"] == "Acme Logistics"

    updated = api_client.patch(
        f"{API}/contacts/{contact['id']}",
        headers=_bearer(token),
        json={"job_title": "VP Operations", "preferred_language": "english"},
    )
    assert updated.status_code == 200
    assert updated.json()["job_title"] == "VP Operations"
    assert updated.json()["preferred_language"] == "english"

    listed = api_client.get(f"{API}/contacts", headers=_bearer(token), params={"q": "Priya"}).json()
    assert listed["total"] == 1

    assert (
        api_client.delete(f"{API}/contacts/{contact['id']}", headers=_bearer(token)).status_code
        == 204
    )


# ------------------------------------------------------------------------- leads
def test_lead_crud_stage_assignment_and_activity(api_client: TestClient, emails: list[str]) -> None:
    owner = _owner(api_client, emails)
    token = owner["access_token"]
    organization_id = owner["organization_id"]

    manager_email = _email("manager")
    emails.append(manager_email)
    _register(
        api_client, email=manager_email, organization_name="Manager Own Org", full_name="Manager"
    )
    manager_membership = _add_member(
        api_client, owner_token=token, email=manager_email, role="manager"
    )
    manager_token = _select(api_client, manager_email, organization_id)

    company = _create_company(api_client, token)
    contact = _create_contact(api_client, token, company_id=company["id"])
    lead = _create_lead(
        api_client,
        token,
        contact_id=contact["id"],
        company_id=company["id"],
        assigned_membership_id=manager_membership["membership_id"],
    )

    assert lead["contact_name"] == "Priya Sharma"
    assert lead["company_name"] == "Acme Logistics"
    assert lead["assignee_name"] == "Manager"
    assert lead["stage"] == "new"
    assert lead["estimated_value"] == 12000.0

    moved = api_client.patch(
        f"{API}/leads/{lead['id']}/stage",
        headers=_bearer(manager_token),
        json={"stage": "qualified"},
    )
    assert moved.status_code == 200
    assert moved.json()["stage"] == "qualified"

    unassigned = api_client.patch(
        f"{API}/leads/{lead['id']}/assignment",
        headers=_bearer(token),
        json={"assigned_membership_id": None},
    )
    assert unassigned.status_code == 200
    assert unassigned.json()["assigned_membership_id"] is None

    activity = api_client.post(
        f"{API}/leads/{lead['id']}/activities",
        headers=_bearer(manager_token),
        json={
            "activity_type": "call",
            "subject": "Discovery call",
            "description": "Discussed ERP integration",
            "due_date": "2026-12-01T10:00:00Z",
        },
    )
    assert activity.status_code == 201, activity.text

    timeline = api_client.get(
        f"{API}/leads/{lead['id']}/activities", headers=_bearer(manager_token)
    )
    assert timeline.status_code == 200
    assert [item["subject"] for item in timeline.json()] == ["Discovery call"]

    archived = api_client.post(f"{API}/leads/{lead['id']}/archive", headers=_bearer(token))
    assert archived.status_code == 200
    assert archived.json()["archived_at"] is not None

    blocked = api_client.patch(
        f"{API}/leads/{lead['id']}/stage",
        headers=_bearer(token),
        json={"stage": "won"},
    )
    assert blocked.status_code == 409

    listed = api_client.get(f"{API}/leads", headers=_bearer(token)).json()
    assert listed["total"] == 0
    archived_list = api_client.get(
        f"{API}/leads", headers=_bearer(token), params={"include_archived": "true"}
    ).json()
    assert archived_list["total"] == 1


def test_lead_search_pagination_and_overview(api_client: TestClient, emails: list[str]) -> None:
    owner = _owner(api_client, emails)
    token = owner["access_token"]
    company = _create_company(api_client, token)
    contact = _create_contact(api_client, token, company_id=company["id"])

    for index in range(3):
        _create_lead(
            api_client,
            token,
            contact_id=contact["id"],
            company_id=company["id"],
            title=f"Lead {index}",
            estimated_value=1000 * (index + 1),
        )

    page = api_client.get(
        f"{API}/leads", headers=_bearer(token), params={"limit": 2, "offset": 0}
    ).json()
    assert page["total"] == 3
    assert len(page["items"]) == 2

    searched = api_client.get(f"{API}/leads", headers=_bearer(token), params={"q": "Lead 2"}).json()
    assert searched["total"] == 1

    overview = api_client.get(f"{API}/crm/overview", headers=_bearer(token)).json()
    assert overview["companies"] == 1
    assert overview["contacts"] == 1
    assert overview["leads_total"] == 3
    assert overview["leads_open"] == 3
    assert overview["pipeline_value"] == 6000.0
    stage_counts = {item["stage"]: item["count"] for item in overview["stages"]}
    assert stage_counts["new"] == 3

    pipeline = api_client.get(f"{API}/crm/pipeline", headers=_bearer(token)).json()
    assert [item["stage"] for item in pipeline] == [
        "new",
        "contacted",
        "qualified",
        "demo_scheduled",
        "proposal",
        "won",
        "lost",
    ]


def test_representative_can_only_access_assigned_leads(
    api_client: TestClient, emails: list[str]
) -> None:
    owner = _owner(api_client, emails)
    token = owner["access_token"]
    organization_id = owner["organization_id"]

    rep_email = _email("rep")
    other_rep_email = _email("rep2")
    emails.extend([rep_email, other_rep_email])
    _register(api_client, email=rep_email, organization_name="Rep Own", full_name="Rep One")
    _register(api_client, email=other_rep_email, organization_name="Rep Own 2", full_name="Rep Two")
    rep_membership = _add_member(
        api_client, owner_token=token, email=rep_email, role="representative"
    )
    _add_member(api_client, owner_token=token, email=other_rep_email, role="representative")
    rep_token = _select(api_client, rep_email, organization_id)

    company = _create_company(api_client, token)
    contact = _create_contact(api_client, token, company_id=company["id"])
    assigned = _create_lead(
        api_client,
        token,
        contact_id=contact["id"],
        company_id=company["id"],
        title="Assigned lead",
        assigned_membership_id=rep_membership["membership_id"],
    )
    _create_lead(
        api_client,
        token,
        contact_id=contact["id"],
        company_id=company["id"],
        title="Unassigned lead",
    )

    visible = api_client.get(f"{API}/leads", headers=_bearer(rep_token)).json()
    assert visible["total"] == 1
    assert visible["items"][0]["id"] == assigned["id"]

    denied = api_client.patch(
        f"{API}/leads/{assigned['id']}/assignment",
        headers=_bearer(rep_token),
        json={"assigned_membership_id": None},
    )
    assert denied.status_code == 403

    forbidden_delete = api_client.delete(
        f"{API}/leads/{assigned['id']}", headers=_bearer(rep_token)
    )
    assert forbidden_delete.status_code == 403


def test_cross_tenant_access_is_blocked(api_client: TestClient, emails: list[str]) -> None:
    owner_a = _owner(api_client, emails)
    company_a = _create_company(api_client, owner_a["access_token"], "Tenant A Co")
    contact_a = _create_contact(api_client, owner_a["access_token"], company_id=company_a["id"])
    lead_a = _create_lead(
        api_client,
        owner_a["access_token"],
        contact_id=contact_a["id"],
        company_id=company_a["id"],
    )

    owner_b = _owner(api_client, emails)
    token_b = owner_b["access_token"]

    assert (
        api_client.get(f"{API}/leads/{lead_a['id']}", headers=_bearer(token_b)).status_code == 404
    )
    assert (
        api_client.get(f"{API}/companies/{company_a['id']}", headers=_bearer(token_b)).status_code
        == 404
    )
    assert (
        api_client.get(f"{API}/contacts/{contact_a['id']}", headers=_bearer(token_b)).status_code
        == 404
    )

    # A relationship from another tenant is rejected when creating a lead.
    company_b = _create_company(api_client, token_b, "Tenant B Co")
    invalid = api_client.post(
        f"{API}/leads",
        headers=_bearer(token_b),
        json={"contact_id": contact_a["id"], "title": "Cross tenant lead"},
    )
    assert invalid.status_code == 422

    assert company_b["id"] != company_a["id"]


def test_validation_and_delete_constraints(api_client: TestClient, emails: list[str]) -> None:
    owner = _owner(api_client, emails)
    token = owner["access_token"]
    company = _create_company(api_client, token)
    contact = _create_contact(api_client, token, company_id=company["id"])
    lead = _create_lead(
        api_client,
        token,
        contact_id=contact["id"],
        company_id=company["id"],
    )

    no_contact = api_client.post(
        f"{API}/leads",
        headers=_bearer(token),
        json={"title": "Missing contact"},
    )
    assert no_contact.status_code == 422

    negative = api_client.post(
        f"{API}/leads",
        headers=_bearer(token),
        json={"contact_id": contact["id"], "title": "Negative", "estimated_value": -1},
    )
    assert negative.status_code == 422

    in_use = api_client.delete(f"{API}/contacts/{contact['id']}", headers=_bearer(token))
    assert in_use.status_code == 409

    assert api_client.delete(f"{API}/leads/{lead['id']}", headers=_bearer(token)).status_code == 204


def test_unauthenticated_crm_requests_are_rejected(api_client: TestClient) -> None:
    assert api_client.get(f"{API}/leads").status_code == 401
    assert api_client.get(f"{API}/companies").status_code == 401
    assert api_client.get(f"{API}/crm/overview").status_code == 401
