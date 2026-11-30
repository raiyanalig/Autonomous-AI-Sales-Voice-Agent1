"""Knowledge base endpoints (Phase 9).

Document upload, listing, deletion and semantic search, all scoped to the active
organization via the tenant dependency and RLS. Upload accepts PDF/DOCX/TXT and
runs extraction, chunking and embedding before the response returns.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile

from app.api.deps.organization import OrganizationContext, require_permission
from app.api.v1.schemas.knowledge import (
    KnowledgeDocumentList,
    KnowledgeDocumentOut,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    RetrievedSource,
)
from app.core.permissions import Permission
from app.db.session import get_db_session
from app.services.knowledge_service import KnowledgeBaseService

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post(
    "/upload",
    response_model=KnowledgeDocumentOut,
    status_code=201,
    summary="Upload and process a company document (PDF, DOCX or TXT)",
)
async def upload_document(
    file: UploadFile = File(...),
    context: OrganizationContext = Depends(require_permission(Permission.KNOWLEDGE_MANAGE)),
    session=Depends(get_db_session),
) -> KnowledgeDocumentOut:
    content = await file.read()
    service = KnowledgeBaseService(session)
    document = await service.upload(
        organization_id=context.organization.id,
        filename=file.filename or "document",
        content_type=file.content_type or "",
        content=content,
    )
    return KnowledgeDocumentOut.model_validate(document)


@router.get(
    "",
    response_model=KnowledgeDocumentList,
    summary="List the organization's knowledge documents",
)
async def list_documents(
    context: OrganizationContext = Depends(require_permission(Permission.KNOWLEDGE_READ)),
    session=Depends(get_db_session),
) -> KnowledgeDocumentList:
    service = KnowledgeBaseService(session)
    documents = await service.list_documents()
    items = [KnowledgeDocumentOut.model_validate(doc) for doc in documents]
    return KnowledgeDocumentList(items=items, total=len(items))


@router.delete(
    "/{document_id}",
    status_code=204,
    summary="Delete a knowledge document and its chunks",
)
async def delete_document(
    document_id: UUID,
    context: OrganizationContext = Depends(require_permission(Permission.KNOWLEDGE_MANAGE)),
    session=Depends(get_db_session),
) -> None:
    await KnowledgeBaseService(session).delete_document(document_id)


@router.post(
    "/search",
    response_model=KnowledgeSearchResponse,
    summary="Semantic search over the organization's knowledge base",
)
async def search_knowledge(
    request: KnowledgeSearchRequest,
    context: OrganizationContext = Depends(require_permission(Permission.KNOWLEDGE_READ)),
    session=Depends(get_db_session),
) -> KnowledgeSearchResponse:
    retrieved = await KnowledgeBaseService(session).retrieve(request.query, top_k=request.top_k)
    items = [
        RetrievedSource(
            document_id=chunk.document_id,
            source_filename=chunk.source_filename,
            source_page=chunk.source_page,
            content=chunk.content,
            score=chunk.score,
        )
        for chunk in retrieved
    ]
    return KnowledgeSearchResponse(query=request.query, items=items, total=len(items))
