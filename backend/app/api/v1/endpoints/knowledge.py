"""Versioned REST APIs for uploading, listing, and deleting company knowledge documents."""

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.dependencies import get_db
from app.rag.knowledge_service import KnowledgeService, get_knowledge_service
from app.rag.schemas import (
    KnowledgeDeleteResponse,
    KnowledgeDocumentListResponse,
    KnowledgeDocumentResponse,
)
from app.schemas.common import ErrorResponse
from app.services.customer_service import get_or_create_demo_tenant

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base (RAG)"])


def _ensure_trusted_demo_context() -> None:
    if settings.ENVIRONMENT == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authentication is required in production before accessing knowledge endpoints.",
        )


@router.post(
    "/upload",
    response_model=KnowledgeDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
    summary="Upload and index a PDF or TXT company document",
)
async def upload_knowledge_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service),
) -> KnowledgeDocumentResponse:
    """Extract text, chunk, embed, and store a tenant-owned knowledge document."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    content_bytes = await file.read()
    return knowledge_service.upload_and_index_document(
        db,
        tenant_id=demo_tenant.id,
        filename=file.filename or "",
        content_bytes=content_bytes,
    )


@router.get(
    "/documents",
    response_model=KnowledgeDocumentListResponse,
    status_code=status.HTTP_200_OK,
    summary="List uploaded company knowledge documents",
)
def list_knowledge_documents(
    db: Session = Depends(get_db),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service),
) -> KnowledgeDocumentListResponse:
    """Return all uploaded knowledge documents belonging to the current tenant."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    return knowledge_service.list_documents(db, tenant_id=demo_tenant.id)


@router.delete(
    "/documents/{document_id}",
    response_model=KnowledgeDeleteResponse,
    status_code=status.HTTP_200_OK,
    responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
    summary="Delete a knowledge document and its chunks",
)
def delete_knowledge_document(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    knowledge_service: KnowledgeService = Depends(get_knowledge_service),
) -> KnowledgeDeleteResponse:
    """Delete a tenant-owned document and cascade-delete its embedded chunks."""
    _ensure_trusted_demo_context()
    demo_tenant = get_or_create_demo_tenant(db)
    return knowledge_service.delete_document(
        db,
        tenant_id=demo_tenant.id,
        document_id=document_id,
    )
