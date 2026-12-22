from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.permissions import require_active_user, require_admin
from app.core.security import LoginRateLimiter
from app.db.session import get_db
from app.models.user import User
from app.schemas.knowledge import (
    KnowledgeActionResponse,
    KnowledgeAssistRequest,
    KnowledgeAssistResponse,
    KnowledgeCategory,
    KnowledgeDeleteResponse,
    KnowledgeDocumentItem,
    KnowledgeDocumentListResponse,
    KnowledgeDocumentPreviewResponse,
    KnowledgeDocumentStatus,
    KnowledgeSearchResponse,
    KnowledgeSearchResultItem,
    UpdateKnowledgeDocumentRequest,
)
from app.services.document_extraction import DocumentValidationError
from app.services.embedding_service import (
    EmbeddingProvider,
    EmbeddingProviderError,
    create_embedding_provider,
)
from app.services.knowledge_service import (
    KnowledgeDocumentNotFoundError,
    KnowledgeLifecycleError,
    archive_knowledge_document,
    delete_knowledge_document,
    get_knowledge_document,
    list_knowledge_documents,
    preview_knowledge_document,
    publish_knowledge_document,
    reindex_knowledge_document,
    update_knowledge_document_metadata,
    upload_and_ingest_document,
)
from app.services.llm_provider import LLMProvider, create_llm_provider
from app.services.rag_service import assist_existing_ticket_with_knowledge
from app.services.ticket_history_service import TicketAccessDeniedError
from app.services.ticket_lifecycle_service import LifecycleTicketNotFoundError
from app.services.translation_service import LanguageValidationError
from app.services.vector_search import search_published_knowledge

router = APIRouter(tags=["knowledge"])

knowledge_upload_rate_limiter = LoginRateLimiter()

_DB_UNAVAILABLE_DETAIL = (
    "Database unavailable. Confirm PostgreSQL is running and migrations are applied."
)


def get_embedding_provider(
    settings: Settings = Depends(get_settings),
) -> EmbeddingProvider:
    """Dependency providing the configured embedding provider (or local fallback)."""
    return create_embedding_provider(settings)


def get_rag_llm_provider(
    settings: Settings = Depends(get_settings),
) -> LLMProvider | None:
    """Dependency providing the configured LLM provider for grounded RAG replies."""
    return create_llm_provider(settings)


@router.post(
    "/knowledge/documents",
    response_model=KnowledgeActionResponse,
    status_code=201,
)
async def upload_knowledge_document(
    file: UploadFile = File(...),
    title: str = Form(..., min_length=2, max_length=200),
    description: str | None = Form(default=None, max_length=2000),
    category: KnowledgeCategory | None = Form(default=None),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedding_provider: EmbeddingProvider = Depends(get_embedding_provider),
) -> KnowledgeActionResponse:
    """Upload, validate, extract, chunk, and embed a Knowledge Base document (Admin only)."""
    rate_key = f"kb_upload:{current_admin.id}"
    knowledge_upload_rate_limiter.check_allowed(
        key=rate_key,
        max_attempts=30,
        window_seconds=3600,
        detail="Too many document uploads in the past hour. Please wait before uploading again.",
    )
    knowledge_upload_rate_limiter.record_failure(key=rate_key, window_seconds=3600)

    max_bytes = settings.knowledge_upload_max_mb * 1024 * 1024
    raw_bytes = await file.read(max_bytes + 1)
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the maximum allowed size of {settings.knowledge_upload_max_mb} MB.",
        )

    try:
        return await upload_and_ingest_document(
            db,
            title=title,
            description=description,
            category=category,
            filename=file.filename,
            content_type=file.content_type,
            raw_bytes=raw_bytes,
            acting_admin=current_admin,
            settings=settings,
            embedding_provider=embedding_provider,
        )
    except DocumentValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get("/knowledge/documents", response_model=KnowledgeDocumentListResponse)
def list_documents(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    status: KnowledgeDocumentStatus | None = Query(default=None),
    category: KnowledgeCategory | None = Query(default=None),
    search: str | None = Query(default=None, max_length=200),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> KnowledgeDocumentListResponse:
    """List Knowledge Base documents with pagination and filters (Admin only)."""
    try:
        return list_knowledge_documents(
            db,
            page=page,
            page_size=page_size,
            status=status,
            category=category,
            search=search,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get("/knowledge/documents/{document_id}", response_model=KnowledgeDocumentItem)
def get_document_detail(
    document_id: str,
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> KnowledgeDocumentItem:
    """Return metadata and indexing status for a single document (Admin only)."""
    try:
        return get_knowledge_document(db, document_id=document_id)
    except KnowledgeDocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get(
    "/knowledge/documents/{document_id}/preview",
    response_model=KnowledgeDocumentPreviewResponse,
)
def preview_document(
    document_id: str,
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> KnowledgeDocumentPreviewResponse:
    """Preview extracted text safely for Admin verification."""
    try:
        return preview_knowledge_document(db, document_id=document_id)
    except KnowledgeDocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.patch(
    "/knowledge/documents/{document_id}",
    response_model=KnowledgeActionResponse,
)
def edit_document_metadata(
    document_id: str,
    payload: UpdateKnowledgeDocumentRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> KnowledgeActionResponse:
    """Update title, description, or category for a Knowledge Base document (Admin only)."""
    try:
        return update_knowledge_document_metadata(
            db,
            document_id=document_id,
            payload=payload,
            acting_admin=current_admin,
        )
    except KnowledgeDocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.post(
    "/knowledge/documents/{document_id}/publish",
    response_model=KnowledgeActionResponse,
)
def publish_document(
    document_id: str,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> KnowledgeActionResponse:
    """Publish an indexed document so Agents can retrieve from it (Admin only)."""
    try:
        return publish_knowledge_document(
            db,
            document_id=document_id,
            acting_admin=current_admin,
        )
    except KnowledgeDocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except KnowledgeLifecycleError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.post(
    "/knowledge/documents/{document_id}/archive",
    response_model=KnowledgeActionResponse,
)
def archive_document(
    document_id: str,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> KnowledgeActionResponse:
    """Archive a Knowledge Base document and exclude it from retrieval (Admin only)."""
    try:
        return archive_knowledge_document(
            db,
            document_id=document_id,
            acting_admin=current_admin,
        )
    except KnowledgeDocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.post(
    "/knowledge/documents/{document_id}/reindex",
    response_model=KnowledgeActionResponse,
)
async def reindex_document(
    document_id: str,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedding_provider: EmbeddingProvider = Depends(get_embedding_provider),
) -> KnowledgeActionResponse:
    """Retry or rebuild embeddings for a Knowledge Base document (Admin only)."""
    try:
        return await reindex_knowledge_document(
            db,
            document_id=document_id,
            acting_admin=current_admin,
            settings=settings,
            embedding_provider=embedding_provider,
        )
    except KnowledgeDocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (KnowledgeLifecycleError, DocumentValidationError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.delete(
    "/knowledge/documents/{document_id}",
    response_model=KnowledgeDeleteResponse,
)
def remove_document(
    document_id: str,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> KnowledgeDeleteResponse:
    """Delete a Knowledge Base document, its chunks, and its stored file (Admin only)."""
    try:
        return delete_knowledge_document(
            db,
            document_id=document_id,
            acting_admin=current_admin,
            settings=settings,
        )
    except KnowledgeDocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc


@router.get("/knowledge/search", response_model=KnowledgeSearchResponse)
async def search_knowledge(
    q: str = Query(..., min_length=2, max_length=500),
    category: KnowledgeCategory | None = Query(default=None),
    limit: int = Query(default=5, ge=1, le=20),
    _current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedding_provider: EmbeddingProvider = Depends(get_embedding_provider),
) -> KnowledgeSearchResponse:
    """Semantic search over PUBLISHED Knowledge Base documents for authenticated users."""
    cleaned_q = q.strip()
    if len(cleaned_q) < 2:
        raise HTTPException(
            status_code=422,
            detail="Search query must contain at least 2 non-whitespace characters.",
        )

    try:
        matches = await search_published_knowledge(
            db,
            query_text=cleaned_q,
            settings=settings,
            embedding_provider=embedding_provider,
            top_k=limit,
            category=category.value if category else None,
        )
    except EmbeddingProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc

    return KnowledgeSearchResponse(
        query=cleaned_q,
        total=len(matches),
        embedding_provider=embedding_provider.provider_name,
        items=[
            KnowledgeSearchResultItem(
                document_id=m.document_id,
                title=m.title,
                category=m.category,
                chunk_id=m.chunk_id,
                chunk_index=m.chunk_index,
                page_number=m.page_number,
                section_title=m.section_title,
                excerpt=m.excerpt,
                score=m.score,
            )
            for m in matches
        ],
    )


@router.post(
    "/tickets/{ticket_id}/ai/knowledge-assist",
    response_model=KnowledgeAssistResponse,
)
async def knowledge_assist_for_ticket(
    ticket_id: str,
    payload: KnowledgeAssistRequest | None = Body(default=None),
    current_user: User = Depends(require_active_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    embedding_provider: EmbeddingProvider = Depends(get_embedding_provider),
    llm_provider: LLMProvider | None = Depends(get_rag_llm_provider),
) -> KnowledgeAssistResponse:
    """Retrieve published Knowledge Base sources and generate a grounded multilingual reply draft."""
    try:
        return await assist_existing_ticket_with_knowledge(
            db,
            ticket_id=ticket_id,
            current_user=current_user,
            settings=settings,
            llm_provider=llm_provider,
            embedding_provider=embedding_provider,
            reply_language=payload.reply_language if payload else None,
            use_knowledge_base=payload.use_knowledge_base if payload else True,
        )
    except LanguageValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LifecycleTicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TicketAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except EmbeddingProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=_DB_UNAVAILABLE_DETAIL) from exc
