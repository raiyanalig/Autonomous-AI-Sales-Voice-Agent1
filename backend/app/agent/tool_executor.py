"""Trusted backend tool registry and tenant-isolated execution sandbox."""

from typing import Any, Callable, Dict, List, Tuple
import uuid

from fastapi import HTTPException
from pydantic import BaseModel, ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.agent.tool_schemas import (
    BookAppointmentInput,
    CheckAvailabilityInput,
    CreateCustomerInput,
    EscalateToHumanInput,
    GetAppointmentDetailsInput,
    GetLeadDetailsInput,
    RescheduleAppointmentInput,
    SearchCustomerInput,
    UpdateCustomerInput,
    UpdateLeadInput,
)
from app.ai.schemas import ToolDefinition
from app.core.logging import logger
from app.models.audit_log import AuditLog
from app.services import appointment_service, crm_service, summary_service


class AgentToolExecutor:
    """Executes only whitelisted CRM, appointment, and escalation tools within `tenant_id`."""

    def __init__(
        self,
        db: Session,
        *,
        tenant_id: uuid.UUID,
        default_customer_id: uuid.UUID,
        default_conversation_id: uuid.UUID,
    ) -> None:
        self._db = db
        self._tenant_id = tenant_id
        self._default_customer_id = default_customer_id
        self._default_conversation_id = default_conversation_id

        self._registry: Dict[str, Tuple[type[BaseModel], str, Callable[[Any], Dict[str, Any]]]] = {
            "search_customer": (
                SearchCustomerInput,
                "Search existing customers in the CRM by name, email, or phone number.",
                self._run_search_customer,
            ),
            "create_customer": (
                CreateCustomerInput,
                "Create a new customer record in the CRM.",
                self._run_create_customer,
            ),
            "update_customer": (
                UpdateCustomerInput,
                "Update an existing customer's CRM profile (name, email, phone, company).",
                self._run_update_customer,
            ),
            "get_lead_details": (
                GetLeadDetailsInput,
                "Get lead score, classification (HOT/WARM/COLD), and qualification fields.",
                self._run_get_lead_details,
            ),
            "update_lead": (
                UpdateLeadInput,
                "Update lead qualification fields, score (0-100), or classification.",
                self._run_update_lead,
            ),
            "check_appointment_availability": (
                CheckAvailabilityInput,
                "Check calendar availability for a timezone-aware UTC date/time slot.",
                self._run_check_availability,
            ),
            "book_appointment": (
                BookAppointmentInput,
                "Book an appointment ONLY after the customer explicitly confirms the slot.",
                self._run_book_appointment,
            ),
            "get_appointment_details": (
                GetAppointmentDetailsInput,
                "Retrieve an appointment by ID or list appointments for a customer.",
                self._run_get_appointment_details,
            ),
            "reschedule_appointment": (
                RescheduleAppointmentInput,
                "Reschedule or cancel an existing appointment after checking availability.",
                self._run_reschedule_appointment,
            ),
            "escalate_to_human": (
                EscalateToHumanInput,
                "Log an escalation for human specialist follow-up when requested or frustrated.",
                self._run_escalate_to_human,
            ),
        }

    def get_tool_definitions(self) -> List[ToolDefinition]:
        """Return schema definitions for all whitelisted tools exposed to the LLM."""
        return [
            ToolDefinition(
                name=name,
                description=desc,
                parameters_json_schema=schema_cls.model_json_schema(),
            )
            for name, (schema_cls, desc, _fn) in self._registry.items()
        ]

    def execute(self, tool_name: str, raw_arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Validate tool name and arguments, execute safely, and audit the execution."""
        entry = self._registry.get(tool_name)
        if entry is None:
            logger.warning("Blocked unauthorized/unknown tool call: %s", tool_name)
            return {
                "success": False,
                "error": "unauthorized_tool",
                "message": f"Tool '{tool_name}' is not permitted.",
            }

        schema_cls, _desc, handler = entry
        try:
            validated_args = schema_cls.model_validate(raw_arguments)
        except ValidationError as exc:
            return {
                "success": False,
                "error": "invalid_arguments",
                "message": "Tool arguments failed schema validation.",
                "details": [
                    {
                        "field": ".".join(str(p) for p in err.get("loc", [])),
                        "message": err.get("msg"),
                    }
                    for err in exc.errors()
                ],
            }

        try:
            output = handler(validated_args)
            self._record_audit(tool_name, bool(output.get("success", True)))
            return output
        except HTTPException as exc:
            self._record_audit(tool_name, False)
            return {
                "success": False,
                "error": f"http_{exc.status_code}",
                "message": str(exc.detail),
            }
        except SQLAlchemyError as exc:
            self._db.rollback()
            logger.error("Database failure inside tool '%s': %s", tool_name, type(exc).__name__)
            return {
                "success": False,
                "error": "database_error",
                "message": "Database operation failed while executing tool.",
            }

    def _record_audit(self, tool_name: str, success: bool) -> None:
        try:
            self._db.add(
                AuditLog(
                    tenant_id=self._tenant_id,
                    user_id=None,
                    action="AGENT_TOOL_CALL",
                    entity_type="conversation",
                    entity_id=self._default_conversation_id,
                    details={"tool_name": tool_name, "success": success},
                )
            )
            self._db.commit()
        except SQLAlchemyError:
            self._db.rollback()

    def _run_search_customer(self, args: SearchCustomerInput) -> Dict[str, Any]:
        customers = crm_service.search_customers(
            self._db,
            tenant_id=self._tenant_id,
            query=args.query,
            email=str(args.email) if args.email else None,
            phone_number=args.phone_number,
        )
        return {
            "success": True,
            "count": len(customers),
            "customers": [
                {
                    "id": str(c.id),
                    "full_name": c.full_name,
                    "email": c.email,
                    "company_name": c.company_name,
                }
                for c in customers
            ],
        }

    def _run_create_customer(self, args: CreateCustomerInput) -> Dict[str, Any]:
        customer = crm_service.create_customer_record(
            self._db,
            tenant_id=self._tenant_id,
            full_name=args.full_name,
            email=str(args.email) if args.email else None,
            phone_number=args.phone_number,
            company_name=args.company_name,
            company_size=args.company_size,
            source=args.source,
        )
        return {
            "success": True,
            "customer_id": str(customer.id),
            "full_name": customer.full_name,
            "email": customer.email,
            "company_name": customer.company_name,
        }

    def _run_update_customer(self, args: UpdateCustomerInput) -> Dict[str, Any]:
        target_id = args.customer_id or self._default_customer_id
        customer = crm_service.update_customer_record(
            self._db,
            tenant_id=self._tenant_id,
            customer_id=target_id,
            full_name=args.full_name,
            email=str(args.email) if args.email else None,
            phone_number=args.phone_number,
            company_name=args.company_name,
            company_size=args.company_size,
        )
        return {
            "success": True,
            "customer_id": str(customer.id),
            "full_name": customer.full_name,
            "company_name": customer.company_name,
            "company_size": customer.company_size,
        }

    def _run_get_lead_details(self, args: GetLeadDetailsInput) -> Dict[str, Any]:
        lead = crm_service.get_lead_details(
            self._db,
            tenant_id=self._tenant_id,
            lead_id=args.lead_id,
            customer_id=args.customer_id or self._default_customer_id,
        )
        return {
            "success": True,
            "lead_id": str(lead.id),
            "customer_id": str(lead.customer_id),
            "status": lead.status.value,
            "score": lead.score,
            "product_interest": lead.product_interest,
            "budget": str(lead.budget) if lead.budget is not None else None,
            "purchase_timeline": lead.purchase_timeline,
        }

    def _run_update_lead(self, args: UpdateLeadInput) -> Dict[str, Any]:
        target_customer_id = args.customer_id or self._default_customer_id
        lead = crm_service.update_lead_record(
            self._db,
            tenant_id=self._tenant_id,
            customer_id=target_customer_id if args.lead_id is None else None,
            lead_id=args.lead_id,
            status_value=args.status,
            score=args.score,
            company_size=args.company_size,
            budget=args.budget,
            product_interest=args.product_interest,
            current_solution=args.current_solution,
            purchase_timeline=args.purchase_timeline,
            purchase_intent=args.purchase_intent,
            qualification_reason=args.qualification_reason,
            source_conversation_id=self._default_conversation_id,
        )
        return {
            "success": True,
            "lead_id": str(lead.id),
            "status": lead.status.value,
            "score": lead.score,
        }

    def _run_check_availability(self, args: CheckAvailabilityInput) -> Dict[str, Any]:
        res = appointment_service.check_appointment_availability(
            self._db,
            tenant_id=self._tenant_id,
            start_time=args.start_time,
            end_time=args.end_time,
            duration_minutes=args.duration_minutes,
            assigned_user_id=args.assigned_user_id,
        )
        return {
            "success": True,
            "is_available": res.is_available,
            "requested_start": res.requested_start.isoformat(),
            "requested_end": res.requested_end.isoformat(),
            "conflict_reason": res.conflict_reason,
            "available_slots": [
                {
                    "start_time": s.start_time.isoformat(),
                    "end_time": s.end_time.isoformat(),
                }
                for s in res.available_slots
            ],
        }

    def _run_book_appointment(self, args: BookAppointmentInput) -> Dict[str, Any]:
        if not args.customer_confirmed:
            return {
                "success": False,
                "requires_confirmation": True,
                "message": (
                    "Customer has not confirmed yet. Ask the customer to explicitly confirm "
                    "the date and time before booking."
                ),
            }
        target_customer_id = args.customer_id or self._default_customer_id
        idem_key = args.idempotency_key or (
            f"agent:{self._default_conversation_id}:{args.start_time.isoformat()}"
        )
        appt = appointment_service.book_appointment(
            self._db,
            tenant_id=self._tenant_id,
            customer_id=target_customer_id,
            title=args.title,
            start_time=args.start_time,
            end_time=args.end_time,
            duration_minutes=args.duration_minutes,
            assigned_user_id=args.assigned_user_id,
            source_conversation_id=self._default_conversation_id,
            description=args.description,
            idempotency_key=idem_key,
            confirmed=True,
        )
        return {
            "success": True,
            "appointment_id": str(appt.id),
            "status": appt.status.value,
            "start_time": appt.start_time.isoformat(),
            "end_time": appt.end_time.isoformat(),
            "title": appt.title,
        }

    def _run_get_appointment_details(
        self, args: GetAppointmentDetailsInput
    ) -> Dict[str, Any]:
        if args.appointment_id is not None:
            appt = appointment_service.get_appointment_details(
                self._db,
                tenant_id=self._tenant_id,
                appointment_id=args.appointment_id,
            )
            return {
                "success": True,
                "appointments": [
                    {
                        "id": str(appt.id),
                        "title": appt.title,
                        "status": appt.status.value,
                        "start_time": appt.start_time.isoformat(),
                        "end_time": appt.end_time.isoformat(),
                    }
                ],
            }

        target_customer_id = args.customer_id or self._default_customer_id
        appts = appointment_service.list_appointments(
            self._db,
            tenant_id=self._tenant_id,
            customer_id=target_customer_id,
        )
        return {
            "success": True,
            "appointments": [
                {
                    "id": str(a.id),
                    "title": a.title,
                    "status": a.status.value,
                    "start_time": a.start_time.isoformat(),
                    "end_time": a.end_time.isoformat(),
                }
                for a in appts
            ],
        }

    def _run_reschedule_appointment(
        self, args: RescheduleAppointmentInput
    ) -> Dict[str, Any]:
        appt = appointment_service.update_appointment(
            self._db,
            tenant_id=self._tenant_id,
            appointment_id=args.appointment_id,
            start_time=args.start_time,
            end_time=args.end_time,
            status_value=args.status,
            title=args.title,
        )
        return {
            "success": True,
            "appointment_id": str(appt.id),
            "status": appt.status.value,
            "start_time": appt.start_time.isoformat(),
            "end_time": appt.end_time.isoformat(),
        }

    def _run_escalate_to_human(self, args: EscalateToHumanInput) -> Dict[str, Any]:
        target_conv_id = args.conversation_id or self._default_conversation_id
        res = summary_service.escalate_conversation_to_human(
            self._db,
            tenant_id=self._tenant_id,
            conversation_id=target_conv_id,
            reason=args.reason,
        )
        return {"success": True, **res}
