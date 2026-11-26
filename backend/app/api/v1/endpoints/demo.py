"""Demonstration endpoints for Pydantic request/response validation."""

from fastapi import APIRouter, Request, status

from app.schemas.common import ErrorResponse
from app.schemas.demo import DemoValidationRequest, DemoValidationResponse
from app.utils.request_context import get_request_id

router = APIRouter(prefix="/demo", tags=["Demo & Validation"])


@router.post(
    "/validate",
    response_model=DemoValidationResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "model": ErrorResponse,
            "description": "Structured validation error when input constraints fail.",
        }
    },
    summary="Demonstrate Pydantic request validation",
    description=(
        "Validates a sample contact payload using Pydantic types and constraints "
        "without persisting any data."
    ),
)
async def validate_demo_payload(
    payload: DemoValidationRequest,
    request: Request,
) -> DemoValidationResponse:
    """Validate and echo normalized input data to demonstrate FastAPI + Pydantic."""
    request_id = getattr(request.state, "request_id", None) or get_request_id()
    return DemoValidationResponse(
        valid=True,
        message="Payload validated successfully.",
        validated_data=payload,
        request_id=request_id,
    )
