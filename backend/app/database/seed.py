"""Idempotent development seed script for SalesPilot AI PostgreSQL database.

Run from `backend/`:
    python -m app.database.seed

Creates clearly labelled fictional demo records without duplicating existing data.
"""

import hashlib
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.database.session import SessionLocal
from app.models.appointment import Appointment
from app.models.audit_log import AuditLog
from app.models.conversation import Conversation
from app.models.customer import Customer
from app.models.customer_memory import CustomerMemoryPreference
from app.models.enums import (
    AppointmentStatus,
    ConversationChannel,
    ConversationStatus,
    LeadStatus,
    MemoryConsentStatus,
    MessageRole,
    SubscriptionStatus,
    UserRole,
)
from app.models.lead import Lead
from app.models.message import Message
from app.models.tenant import Tenant
from app.models.user import User

DEMO_TENANT_SLUG = "salespilot-demo"


def _hash_demo_password(raw_password: str) -> str:
    """Create a salted PBKDF2-SHA256 hash so no plaintext passwords are stored."""
    salt = os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        raw_password.encode("utf-8"),
        salt.encode("utf-8"),
        100_000,
    ).hex()
    return f"pbkdf2_sha256$100000${salt}${digest}"


def seed_database(db: Session) -> dict[str, int]:
    """Populate fictional demo records idempotently and return created counts."""
    created_counts = {
        "tenants": 0,
        "users": 0,
        "customers": 0,
        "leads": 0,
        "conversations": 0,
        "messages": 0,
        "appointments": 0,
        "audit_logs": 0,
    }

    # 1. One demo tenant
    tenant = db.scalar(select(Tenant).where(Tenant.slug == DEMO_TENANT_SLUG))
    if tenant is None:
        tenant = Tenant(
            name="SalesPilot Demo Corp",
            slug=DEMO_TENANT_SLUG,
            subscription_status=SubscriptionStatus.ACTIVE,
            is_active=True,
        )
        db.add(tenant)
        db.flush()
        created_counts["tenants"] += 1

    # 2. Two demo users (OWNER and SALES_AGENT)
    demo_users_spec = [
        {
            "full_name": "Demo Owner",
            "email": "owner@demo-salespilot.example",
            "role": UserRole.OWNER,
            "password": "DemoOnly-NotForProd-1!",
        },
        {
            "full_name": "Demo Sales Agent",
            "email": "agent@demo-salespilot.example",
            "role": UserRole.SALES_AGENT,
            "password": "DemoOnly-NotForProd-2!",
        },
    ]
    users_by_email: dict[str, User] = {}
    for spec in demo_users_spec:
        user = db.scalar(
            select(User).where(
                User.tenant_id == tenant.id,
                User.email == spec["email"],
            )
        )
        if user is None:
            user = User(
                tenant_id=tenant.id,
                full_name=spec["full_name"],
                email=spec["email"],
                password_hash=_hash_demo_password(spec["password"]),
                role=spec["role"],
                is_active=True,
            )
            db.add(user)
            db.flush()
            created_counts["users"] += 1
        users_by_email[spec["email"]] = user

    sales_agent = users_by_email["agent@demo-salespilot.example"]

    # 3. Five fictional demo customers
    demo_customers_spec = [
        {
            "full_name": "Demo Prospect One",
            "email": "prospect1@example.test",
            "phone_number": "555-0101",
            "company_name": "Northstar Demo Logistics",
            "company_size": "51-200",
            "source": "demo_web_chat",
            "lead_status": LeadStatus.HOT,
            "lead_score": 88,
            "budget": Decimal("24000.00"),
            "timeline": "30 days",
            "intent": "Automate inbound qualification calls",
            "reason": "Demo record: confirmed budget, authority, and 30-day rollout window.",
        },
        {
            "full_name": "Demo Prospect Two",
            "email": "prospect2@example.test",
            "phone_number": "555-0102",
            "company_name": "BluePeak Demo Health",
            "company_size": "201-500",
            "source": "demo_inbound_voice",
            "lead_status": LeadStatus.WARM,
            "lead_score": 68,
            "budget": Decimal("15000.00"),
            "timeline": "Q2",
            "intent": "Evaluate AI appointment scheduling",
            "reason": "Demo record: strong pain point, pending technical review.",
        },
        {
            "full_name": "Demo Prospect Three",
            "email": "prospect3@example.test",
            "phone_number": "555-0103",
            "company_name": "Silverline Demo Retail",
            "company_size": "11-50",
            "source": "demo_referral",
            "lead_status": LeadStatus.COLD,
            "lead_score": 32,
            "budget": Decimal("3000.00"),
            "timeline": "6+ months",
            "intent": "Early market research",
            "reason": "Demo record: no near-term budget allocated.",
        },
        {
            "full_name": "Demo Prospect Four",
            "email": "prospect4@example.test",
            "phone_number": "555-0104",
            "company_name": "Apex Demo FinTech",
            "company_size": "500+",
            "source": "demo_telephone",
            "lead_status": LeadStatus.CONVERTED,
            "lead_score": 95,
            "budget": Decimal("48000.00"),
            "timeline": "Immediate",
            "intent": "Enterprise multi-seat CRM automation",
            "reason": "Demo record: signed pilot agreement after technical demo.",
        },
        {
            "full_name": "Demo Prospect Five",
            "email": "prospect5@example.test",
            "phone_number": "555-0105",
            "company_name": "Harbor Demo Cloud",
            "company_size": "51-200",
            "source": "demo_web_form",
            "lead_status": LeadStatus.LOST,
            "lead_score": 25,
            "budget": Decimal("5000.00"),
            "timeline": "Deferred",
            "intent": "Outbound voice follow-ups",
            "reason": "Demo record: project postponed to next fiscal year.",
        },
    ]

    customers_list: list[Customer] = []
    for spec in demo_customers_spec:
        customer = db.scalar(
            select(Customer).where(
                Customer.tenant_id == tenant.id,
                Customer.email == spec["email"],
            )
        )
        if customer is None:
            customer = Customer(
                tenant_id=tenant.id,
                full_name=spec["full_name"],
                email=spec["email"],
                phone_number=spec["phone_number"],
                company_name=spec["company_name"],
                company_size=spec["company_size"],
                source=spec["source"],
            )
            db.add(customer)
            db.flush()
            created_counts["customers"] += 1

        customers_list.append(customer)

        # 4. Five demo leads (one per demo customer)
        existing_lead = db.scalar(
            select(Lead).where(
                Lead.tenant_id == tenant.id,
                Lead.customer_id == customer.id,
            )
        )
        if existing_lead is None:
            lead = Lead(
                tenant_id=tenant.id,
                customer_id=customer.id,
                status=spec["lead_status"],
                score=spec["lead_score"],
                budget=spec["budget"],
                purchase_timeline=spec["timeline"],
                purchase_intent=spec["intent"],
                qualification_reason=spec["reason"],
            )
            db.add(lead)
            created_counts["leads"] += 1

    db.flush()

    # Enable memory for fictional seed fixtures ONLY when explicitly configured.
    if settings.DEMO_FIXTURE_MEMORY_ENABLED:
        for customer in customers_list:
            existing_pref = db.scalar(
                select(CustomerMemoryPreference).where(
                    CustomerMemoryPreference.tenant_id == tenant.id,
                    CustomerMemoryPreference.customer_id == customer.id,
                )
            )
            if existing_pref is None:
                db.add(
                    CustomerMemoryPreference(
                        tenant_id=tenant.id,
                        customer_id=customer.id,
                        memory_enabled=True,
                        consent_status=MemoryConsentStatus.GRANTED,
                        updated_by="seed_fixture",
                        consented_at=datetime.now(timezone.utc),
                    )
                )

    # 5. Conversations & Messages (idempotent check: seed only if tenant has no conversations yet)
    existing_conv = db.scalar(
        select(Conversation).where(Conversation.tenant_id == tenant.id)
    )
    now_utc = datetime.now(timezone.utc)
    if existing_conv is None:
        conversation_specs = [
            (
                customers_list[0],
                ConversationChannel.WEB,
                ConversationStatus.COMPLETED,
                [
                    (MessageRole.SYSTEM, "Demo session initialized for web sales assistant."),
                    (MessageRole.USER, "Hi, we want to automate inbound lead qualification."),
                    (MessageRole.ASSISTANT, "I can help with that. What is your target rollout timeline?"),
                    (MessageRole.USER, "We are looking to launch within 30 days."),
                ],
            ),
            (
                customers_list[1],
                ConversationChannel.VOICE,
                ConversationStatus.ACTIVE,
                [
                    (MessageRole.USER, "Can SalesPilot AI book discovery calls directly?"),
                    (MessageRole.ASSISTANT, "Yes, it checks availability and schedules UTC calendar slots."),
                ],
            ),
            (
                customers_list[3],
                ConversationChannel.TELEPHONE,
                ConversationStatus.COMPLETED,
                [
                    (MessageRole.USER, "We need enterprise CRM automation for 25 reps."),
                    (MessageRole.ASSISTANT, "Let me book a technical onboarding session for your team."),
                ],
            ),
        ]

        for idx, (cust, channel, conv_status, msgs) in enumerate(conversation_specs):
            started = now_utc - timedelta(hours=3 - idx)
            ended = started + timedelta(minutes=12) if conv_status == ConversationStatus.COMPLETED else None
            conv = Conversation(
                tenant_id=tenant.id,
                customer_id=cust.id,
                channel=channel,
                status=conv_status,
                started_at=started,
                ended_at=ended,
            )
            db.add(conv)
            db.flush()
            created_counts["conversations"] += 1

            for msg_idx, (role, content) in enumerate(msgs):
                db.add(
                    Message(
                        tenant_id=tenant.id,
                        conversation_id=conv.id,
                        role=role,
                        content=content,
                        created_at=started + timedelta(seconds=msg_idx * 20),
                    )
                )
                created_counts["messages"] += 1

    # 6. Two demo appointments (UTC timestamps)
    existing_appt = db.scalar(
        select(Appointment).where(Appointment.tenant_id == tenant.id)
    )
    if existing_appt is None:
        appt_1_start = (now_utc + timedelta(days=1)).replace(minute=0, second=0, microsecond=0)
        appt_2_start = (now_utc + timedelta(days=2)).replace(minute=0, second=0, microsecond=0)
        appointments = [
            Appointment(
                tenant_id=tenant.id,
                customer_id=customers_list[0].id,
                assigned_user_id=sales_agent.id,
                title="Demo Discovery Call — Northstar Demo Logistics",
                description="Review inbound call volume and CRM integration requirements.",
                start_time=appt_1_start,
                end_time=appt_1_start + timedelta(minutes=30),
                status=AppointmentStatus.SCHEDULED,
            ),
            Appointment(
                tenant_id=tenant.id,
                customer_id=customers_list[1].id,
                assigned_user_id=sales_agent.id,
                title="Demo Architecture Walkthrough — BluePeak Demo Health",
                description="Discuss appointment booking automation workflow.",
                start_time=appt_2_start,
                end_time=appt_2_start + timedelta(minutes=45),
                status=AppointmentStatus.SCHEDULED,
            ),
        ]
        db.add_all(appointments)
        created_counts["appointments"] += len(appointments)

    # 7. Non-sensitive system audit log entry on initial seed
    if any(v > 0 for k, v in created_counts.items() if k != "audit_logs"):
        db.add(
            AuditLog(
                tenant_id=tenant.id,
                user_id=None,
                action="SEED_DEMO_DATA",
                entity_type="tenant",
                entity_id=tenant.id,
                details={"created_counts": dict(created_counts)},
            )
        )
        created_counts["audit_logs"] += 1

    db.commit()
    return created_counts


def main() -> None:
    """CLI entrypoint for running the development database seed."""
    with SessionLocal() as db:
        counts = seed_database(db)
    logger.info("Seed completed successfully: %s", counts)
    print("Seed completed:", counts)


if __name__ == "__main__":
    main()
