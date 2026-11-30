"""Integration tests for Phase 10 sales intelligence persistence.

Verifies against real PostgreSQL (with RLS active) that call transcripts are
durably stored, associated with a lead, isolated between tenants, and that the
explainable score snapshots accumulate as history.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.permissions import OrganizationRole
from app.db.models.contact import Contact
from app.db.models.lead import Lead
from app.services.sales_intelligence_service import SalesIntelligenceService

pytestmark = pytest.mark.integration

_BODY_PURCHASE = (
    "We are looking for a CRM. We have a budget of 50000 rupees and I have "
    "the final say. We need to start this month. Let's do it, send the proposal."
)
_BODY_OBJECTION = "सर, यह बहुत महंगा है। हमारे पास अभी बजट नहीं है। हम सोचना होगा।"


def _owner_actor() -> SimpleNamespace:
    return SimpleNamespace(role=OrganizationRole.OWNER, id=uuid4())


async def _seed_lead(admin_engine: AsyncEngine, org: UUID) -> UUID:
    contact_id, lead_id = uuid4(), uuid4()
    async with admin_engine.begin() as connection:
        await connection.execute(
            insert(Contact),
            {
                "id": contact_id,
                "organization_id": org,
                "full_name": f"Contact {org.hex[:6]}",
                "preferred_language": "english",
            },
        )
        await connection.execute(
            insert(Lead),
            {
                "id": lead_id,
                "organization_id": org,
                "contact_id": contact_id,
                "title": f"Lead {org.hex[:6]}",
                "source": "website",
                "priority": "medium",
                "stage": "qualified",
                "estimated_value": 60000,
            },
        )
    return lead_id


@pytest.fixture(name="lead_a")
async def lead_a_fixture(
    admin_engine: AsyncEngine,
    tenants,
) -> AsyncIterator[UUID]:
    lead_id = await _seed_lead(admin_engine, tenants.organization_a)
    yield lead_id


@pytest.fixture(name="lead_b")
async def lead_b_fixture(
    admin_engine: AsyncEngine,
    tenants,
) -> AsyncIterator[UUID]:
    lead_id = await _seed_lead(admin_engine, tenants.organization_b)
    yield lead_id


def _service(
    app_session_factory: async_sessionmaker[AsyncSession],
    actor: SimpleNamespace,
):
    return SalesIntelligenceService(app_session_factory(), actor)


async def test_transcript_persists_and_is_associated_with_lead(
    app_session_factory,
    tenants,
    lead_a: UUID,
) -> None:
    svc = SalesIntelligenceService(app_session_factory(), _owner_actor())
    analysis = await svc.analyze_call(
        organization_id=tenants.organization_a,
        lead_id=lead_a,
        transcript=_BODY_PURCHASE,
        language="en",
    )
    assert len(analysis.summary) > 0
    assert analysis.buying_signals
    # It is linked to the correct lead.
    assert analysis.lead_id == lead_a

    current, analyses = await svc.current(organization_id=tenants.organization_a, lead_id=lead_a)
    assert len(analyses) == 1
    assert analyses[0].id == analysis.id
    # Analysing a call also produced an explainable score snapshot.
    assert current is not None
    assert 0 <= current.score <= 100


async def test_call_to_activity_association_is_preserved(
    app_session_factory,
    admin_engine,
    tenants,
    lead_a: UUID,
) -> None:
    # Create a call activity via the migration role, then link an analysis to it.
    from app.db.models.activity import Activity

    activity_id = uuid4()
    async with admin_engine.begin() as connection:
        await connection.execute(
            insert(Activity),
            {
                "id": activity_id,
                "organization_id": tenants.organization_a,
                "lead_id": lead_a,
                "activity_type": "call",
                "subject": "Discovery call",
            },
        )

    svc = SalesIntelligenceService(app_session_factory(), _owner_actor())
    analysis = await svc.analyze_call(
        organization_id=tenants.organization_a,
        lead_id=lead_a,
        transcript=_BODY_PURCHASE,
        activity_id=activity_id,
    )
    assert analysis.activity_id == activity_id

    listed = await svc.list_call_analyses(organization_id=tenants.organization_a, lead_id=lead_a)
    assert any(a.id == analysis.id for a in listed)


async def test_hindi_transcript_is_supported(
    app_session_factory,
    tenants,
    lead_a: UUID,
) -> None:
    svc = SalesIntelligenceService(app_session_factory(), _owner_actor())
    analysis = await svc.analyze_call(
        organization_id=tenants.organization_a,
        lead_id=lead_a,
        transcript=_BODY_OBJECTION,
        language="hi",
    )
    assert analysis.language == "hi"
    assert analysis.objections
    assert analysis.intent.value == "objection"


async def test_tenant_isolation_prevents_cross_org_reads(
    app_session_factory,
    tenants,
    lead_a: UUID,
    lead_b: UUID,
) -> None:
    # Analyze a call on org A's lead.
    svc_a = SalesIntelligenceService(app_session_factory(), _owner_actor())
    await svc_a.analyze_call(
        organization_id=tenants.organization_a, lead_id=lead_a, transcript=_BODY_PURCHASE
    )

    # Org B must see none of org A's analyses for its own lead.
    svc_b = SalesIntelligenceService(app_session_factory(), _owner_actor())
    analyses_b = await svc_b.list_call_analyses(
        organization_id=tenants.organization_b, lead_id=lead_b
    )
    assert analyses_b == []

    # Org B cannot even read org A's lead under RLS (raises not-found).
    from app.core.errors import CRMNotFoundError

    with pytest.raises(CRMNotFoundError):
        current, _ = await svc_b.current(organization_id=tenants.organization_b, lead_id=lead_a)

    # Org A still sees its own analysis.
    current_a, analyses_a = await svc_a.current(
        organization_id=tenants.organization_a, lead_id=lead_a
    )
    assert len(analyses_a) == 1


async def test_score_history_accumulates_snapshots(
    app_session_factory,
    tenants,
    lead_a: UUID,
) -> None:
    svc = SalesIntelligenceService(app_session_factory(), _owner_actor())
    await svc.analyze_call(
        organization_id=tenants.organization_a, lead_id=lead_a, transcript=_BODY_PURCHASE
    )
    await svc.reanalyze_lead(organization_id=tenants.organization_a, lead_id=lead_a)
    await svc.reanalyze_lead(organization_id=tenants.organization_a, lead_id=lead_a)

    history = await svc.score_history(organization_id=tenants.organization_a, lead_id=lead_a)
    assert len(history) >= 3
    # History is returned newest first.
    timestamps = [h.created_at for h in history]
    assert timestamps == sorted(timestamps, reverse=True)
    assert all(0 <= h.score <= 100 for h in history)
