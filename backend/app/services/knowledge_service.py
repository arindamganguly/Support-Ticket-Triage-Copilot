from datetime import datetime, timezone
import json
import logging
import math
from pathlib import Path
import uuid

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.ai_generation_source import AIGenerationSource
from app.models.knowledge_audit_log import KnowledgeAuditLog
from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument
from app.models.user import User
from app.schemas.knowledge import (
    KnowledgeActionResponse,
    KnowledgeCategory,
    KnowledgeDeleteResponse,
    KnowledgeDocumentItem,
    KnowledgeDocumentListResponse,
    KnowledgeDocumentPreviewResponse,
    KnowledgeDocumentStatus,
    UpdateKnowledgeDocumentRequest,
)
from app.services.document_chunking import chunk_extracted_document
from app.services.document_extraction import (
    DocumentExtractionError,
    DocumentValidationError,
    ExtractedDocument,
    ExtractedSegment,
    extract_document_text,
    validate_upload_metadata,
)
from app.services.embedding_service import EmbeddingProvider, EmbeddingProviderError
from app.services.ticket_history_service import _ensure_utc, _ensure_utc_optional

logger = logging.getLogger("app.security")

PREVIEW_MAX_CHARS = 12000


class KnowledgeDocumentNotFoundError(Exception):
    """Raised when a Knowledge Base document ID does not exist."""


class KnowledgeLifecycleError(Exception):
    """Raised when a requested Knowledge Base state transition is invalid."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _escape_like_pattern(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _record_audit(
    db: Session,
    *,
    document_id: str,
    actor_id: str,
    action: str,
    details: str | None = None,
) -> None:
    db.add(
        KnowledgeAuditLog(
            document_id=document_id,
            actor_id=actor_id,
            action=action,
            details=details[:500] if details else None,
            created_at=_utc_now(),
        )
    )


def _to_document_item(
    doc: KnowledgeDocument,
    creator_name: str | None = None,
) -> KnowledgeDocumentItem:
    return KnowledgeDocumentItem(
        id=doc.id,
        title=doc.title,
        description=doc.description,
        category=KnowledgeCategory(doc.category) if doc.category else None,
        original_filename=doc.original_filename,
        mime_type=doc.mime_type,
        file_size=doc.file_size,
        status=KnowledgeDocumentStatus(doc.status),
        version=doc.version,
        published_version=doc.published_version,
        chunk_count=doc.chunk_count,
        embedding_provider=doc.embedding_provider,
        embedding_model=doc.embedding_model,
        created_by_id=doc.created_by_id,
        created_by_name=creator_name,
        created_at=_ensure_utc(doc.created_at),
        updated_at=_ensure_utc(doc.updated_at),
        published_at=_ensure_utc_optional(doc.published_at),
        error_message=doc.error_message,
    )


def _safe_storage_file_path(settings: Settings, storage_key: str) -> Path:
    """Resolve storage_key inside the configured non-public storage directory safely."""
    base_dir = settings.knowledge_storage_path.resolve()
    base_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(storage_key).name
    resolved = (base_dir / safe_name).resolve()
    if resolved.parent != base_dir:
        raise DocumentValidationError("Invalid internal storage path.", status_code=400)
    return resolved


def _persist_raw_upload(settings: Settings, storage_key: str, raw_bytes: bytes) -> Path:
    target = _safe_storage_file_path(settings, storage_key)
    target.write_bytes(raw_bytes)
    return target


def _delete_stored_file(settings: Settings, storage_key: str) -> None:
    try:
        target = _safe_storage_file_path(settings, storage_key)
        if target.exists():
            target.unlink()
    except Exception:
        logger.warning("Unable to delete stored file for storage_key=%s", storage_key)


async def upload_and_ingest_document(
    db: Session,
    *,
    title: str,
    description: str | None,
    category: KnowledgeCategory | None,
    filename: str | None,
    content_type: str | None,
    raw_bytes: bytes,
    acting_admin: User,
    settings: Settings,
    embedding_provider: EmbeddingProvider,
) -> KnowledgeActionResponse:
    """Validate, store, extract, chunk, and embed an Admin-uploaded Knowledge Base document."""
    cleaned_title = title.strip()
    if len(cleaned_title) < 2 or len(cleaned_title) > 200:
        raise DocumentValidationError(
            "Title must be between 2 and 200 characters.", status_code=422
        )

    max_bytes = settings.knowledge_upload_max_mb * 1024 * 1024
    safe_name, ext, canonical_mime = validate_upload_metadata(
        filename=filename,
        content_type=content_type,
        raw_bytes=raw_bytes,
        max_bytes=max_bytes,
    )

    try:
        extracted = extract_document_text(
            filename=safe_name,
            content_type=content_type,
            raw_bytes=raw_bytes,
            max_bytes=max_bytes,
        )
    except DocumentExtractionError as exc:
        raise DocumentValidationError(str(exc), status_code=422) from exc

    chunks = chunk_extracted_document(
        extracted,
        chunk_size=settings.knowledge_chunk_size,
        chunk_overlap=settings.knowledge_chunk_overlap,
    )
    if not chunks:
        raise DocumentValidationError(
            "No indexable text chunks could be created from the uploaded file.",
            status_code=422,
        )

    doc_id = str(uuid.uuid4())
    storage_key = f"{doc_id}_v1{ext}"
    _persist_raw_upload(settings, storage_key, raw_bytes)

    now = _utc_now()
    doc = KnowledgeDocument(
        id=doc_id,
        title=cleaned_title,
        description=description.strip() if description and description.strip() else None,
        category=category.value if category else None,
        original_filename=safe_name,
        storage_key=storage_key,
        mime_type=canonical_mime,
        file_size=len(raw_bytes),
        status=KnowledgeDocumentStatus.PROCESSING.value,
        version=1,
        published_version=None,
        extracted_text=extracted.full_text,
        chunk_count=0,
        created_by_id=acting_admin.id,
        created_at=now,
        updated_at=now,
        error_message=None,
    )
    db.add(doc)
    _record_audit(
        db,
        document_id=doc.id,
        actor_id=acting_admin.id,
        action="UPLOADED",
        details=f"Uploaded '{cleaned_title}' ({canonical_mime}, {len(raw_bytes)} bytes).",
    )
    db.commit()
    db.refresh(doc)

    try:
        vectors = await embedding_provider.embed_texts(
            [chunk.content for chunk in chunks],
            task_type="RETRIEVAL_DOCUMENT",
        )
        if len(vectors) != len(chunks):
            raise EmbeddingProviderError("Embedding output count mismatch.")

        for chunk, vector in zip(chunks, vectors):
            db.add(
                KnowledgeChunk(
                    document_id=doc.id,
                    document_version=1,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    token_estimate=chunk.token_estimate,
                    embedding_json=json.dumps(vector),
                    embedding_dim=len(vector),
                    embedding_model=embedding_provider.model_name,
                    embedding_provider=embedding_provider.provider_name,
                    page_number=chunk.page_number,
                    section_title=chunk.section_title,
                    created_at=_utc_now(),
                )
            )

        doc.status = KnowledgeDocumentStatus.INDEXED.value
        doc.chunk_count = len(chunks)
        doc.embedding_provider = embedding_provider.provider_name
        doc.embedding_model = embedding_provider.model_name
        doc.error_message = None
        doc.updated_at = _utc_now()
        _record_audit(
            db,
            document_id=doc.id,
            actor_id=acting_admin.id,
            action="INDEXED",
            details=f"Indexed {len(chunks)} chunks with {embedding_provider.provider_name}.",
        )
        db.commit()
        db.refresh(doc)
    except Exception as exc:
        db.rollback()
        failed_doc = db.get(KnowledgeDocument, doc_id)
        if failed_doc is not None:
            db.execute(
                delete(KnowledgeChunk).where(
                    KnowledgeChunk.document_id == doc_id,
                    KnowledgeChunk.document_version == 1,
                )
            )
            failed_doc.status = KnowledgeDocumentStatus.FAILED.value
            failed_doc.chunk_count = 0
            failed_doc.error_message = (
                str(exc)
                if isinstance(exc, EmbeddingProviderError)
                else "Document indexing failed. Please retry re-indexing."
            )
            failed_doc.updated_at = _utc_now()
            _record_audit(
                db,
                document_id=doc_id,
                actor_id=acting_admin.id,
                action="INDEX_FAILED",
                details=failed_doc.error_message,
            )
            db.commit()
            db.refresh(failed_doc)
            doc = failed_doc

    logger.info(
        "Knowledge document upload processed: doc_id=%s actor_id=%s status=%s chunks=%s",
        doc.id,
        acting_admin.id,
        doc.status,
        doc.chunk_count,
    )
    msg = (
        "Document uploaded and indexed. Review preview and publish when ready."
        if doc.status == KnowledgeDocumentStatus.INDEXED.value
        else "Document uploaded, but indexing failed. Inspect the error and retry re-indexing."
    )
    return KnowledgeActionResponse(
        message=msg,
        document=_to_document_item(doc, creator_name=acting_admin.name),
    )


async def reindex_knowledge_document(
    db: Session,
    *,
    document_id: str,
    acting_admin: User,
    settings: Settings,
    embedding_provider: EmbeddingProvider,
) -> KnowledgeActionResponse:
    """Re-chunk and re-embed a document into a new version without mixing old/new active chunks."""
    doc = db.get(KnowledgeDocument, document_id)
    if doc is None:
        raise KnowledgeDocumentNotFoundError(
            f"Knowledge document '{document_id}' was not found."
        )

    creator = db.get(User, doc.created_by_id)
    creator_name = creator.name if creator else None

    if doc.status == KnowledgeDocumentStatus.ARCHIVED.value:
        raise KnowledgeLifecycleError(
            "Archived documents must be published or unarchived via re-index only after restoring. Use publish or upload a new version."
        )

    stored_path = _safe_storage_file_path(settings, doc.storage_key)
    extracted: ExtractedDocument | None = None
    if stored_path.exists():
        raw_bytes = stored_path.read_bytes()
        extracted = extract_document_text(
            filename=doc.original_filename,
            content_type=doc.mime_type,
            raw_bytes=raw_bytes,
            max_bytes=settings.knowledge_upload_max_mb * 1024 * 1024,
        )
    elif doc.extracted_text and doc.extracted_text.strip():
        extracted = ExtractedDocument(
            segments=[ExtractedSegment(text=doc.extracted_text)],
            full_text=doc.extracted_text,
            detected_mime=doc.mime_type,
            original_filename=doc.original_filename,
        )
    else:
        raise KnowledgeLifecycleError(
            "Source content is missing for this document and cannot be re-indexed."
        )

    chunks = chunk_extracted_document(
        extracted,
        chunk_size=settings.knowledge_chunk_size,
        chunk_overlap=settings.knowledge_chunk_overlap,
    )
    if not chunks:
        raise KnowledgeLifecycleError("No indexable chunks were extracted during re-index.")

    was_published = doc.status == KnowledgeDocumentStatus.PUBLISHED.value and doc.published_version is not None
    next_version = doc.version + 1

    try:
        vectors = await embedding_provider.embed_texts(
            [chunk.content for chunk in chunks],
            task_type="RETRIEVAL_DOCUMENT",
        )
        if len(vectors) != len(chunks):
            raise EmbeddingProviderError("Embedding output count mismatch.")

        for chunk, vector in zip(chunks, vectors):
            db.add(
                KnowledgeChunk(
                    document_id=doc.id,
                    document_version=next_version,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    token_estimate=chunk.token_estimate,
                    embedding_json=json.dumps(vector),
                    embedding_dim=len(vector),
                    embedding_model=embedding_provider.model_name,
                    embedding_provider=embedding_provider.provider_name,
                    page_number=chunk.page_number,
                    section_title=chunk.section_title,
                    created_at=_utc_now(),
                )
            )

        doc.version = next_version
        doc.extracted_text = extracted.full_text
        doc.chunk_count = len(chunks)
        doc.embedding_provider = embedding_provider.provider_name
        doc.embedding_model = embedding_provider.model_name
        doc.error_message = None
        doc.updated_at = _utc_now()
        if was_published:
            doc.published_version = next_version
        else:
            doc.status = KnowledgeDocumentStatus.INDEXED.value

        db.flush()
        # Clean up stale chunks from prior versions after new version succeeds
        db.execute(
            delete(KnowledgeChunk).where(
                KnowledgeChunk.document_id == doc.id,
                KnowledgeChunk.document_version != next_version,
            )
        )
        _record_audit(
            db,
            document_id=doc.id,
            actor_id=acting_admin.id,
            action="REINDEXED",
            details=f"Re-indexed as v{next_version} ({len(chunks)} chunks).",
        )
        db.commit()
        db.refresh(doc)
    except Exception as exc:
        db.rollback()
        # Preserve prior valid published version if it existed; otherwise mark FAILED
        current_doc = db.get(KnowledgeDocument, document_id)
        if current_doc is not None:
            db.execute(
                delete(KnowledgeChunk).where(
                    KnowledgeChunk.document_id == document_id,
                    KnowledgeChunk.document_version == next_version,
                )
            )
            current_doc.error_message = (
                str(exc)
                if isinstance(exc, EmbeddingProviderError)
                else "Re-indexing failed. Previous index state preserved where available."
            )
            if not was_published:
                current_doc.status = KnowledgeDocumentStatus.FAILED.value
                current_doc.chunk_count = 0
            current_doc.updated_at = _utc_now()
            _record_audit(
                db,
                document_id=document_id,
                actor_id=acting_admin.id,
                action="INDEX_FAILED",
                details=current_doc.error_message,
            )
            db.commit()
            db.refresh(current_doc)
            doc = current_doc

    return KnowledgeActionResponse(
        message=(
            f"Document re-indexed to version {doc.version}."
            if not doc.error_message
            else f"Re-indexing failed: {doc.error_message}"
        ),
        document=_to_document_item(doc, creator_name=creator_name),
    )


def list_knowledge_documents(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 10,
    status: KnowledgeDocumentStatus | None = None,
    category: KnowledgeCategory | None = None,
    search: str | None = None,
) -> KnowledgeDocumentListResponse:
    """Return paginated Knowledge Base documents for Admin management."""
    conditions = []
    if status is not None:
        conditions.append(KnowledgeDocument.status == status.value)
    if category is not None:
        conditions.append(KnowledgeDocument.category == category.value)
    if search and search.strip():
        pattern = f"%{_escape_like_pattern(search.strip())}%"
        conditions.append(
            or_(
                KnowledgeDocument.title.ilike(pattern, escape="\\"),
                KnowledgeDocument.original_filename.ilike(pattern, escape="\\"),
            )
        )

    total_stmt = select(func.count()).select_from(KnowledgeDocument)
    if conditions:
        total_stmt = total_stmt.where(*conditions)
    total = db.scalar(total_stmt) or 0
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    rows_stmt = (
        select(KnowledgeDocument, User.name)
        .outerjoin(User, KnowledgeDocument.created_by_id == User.id)
    )
    if conditions:
        rows_stmt = rows_stmt.where(*conditions)

    rows = db.execute(
        rows_stmt.order_by(KnowledgeDocument.updated_at.desc(), KnowledgeDocument.id.desc())
        .offset(offset)
        .limit(page_size)
    ).all()

    return KnowledgeDocumentListResponse(
        items=[_to_document_item(doc, creator_name=name) for doc, name in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_knowledge_document(db: Session, *, document_id: str) -> KnowledgeDocumentItem:
    """Return metadata for a single Knowledge Base document (Admin only)."""
    row = db.execute(
        select(KnowledgeDocument, User.name)
        .outerjoin(User, KnowledgeDocument.created_by_id == User.id)
        .where(KnowledgeDocument.id == document_id)
    ).first()
    if row is None:
        raise KnowledgeDocumentNotFoundError(
            f"Knowledge document '{document_id}' was not found."
        )
    doc, creator_name = row
    return _to_document_item(doc, creator_name=creator_name)


def preview_knowledge_document(
    db: Session,
    *,
    document_id: str,
) -> KnowledgeDocumentPreviewResponse:
    """Return bounded extracted text preview for Admin inspection."""
    doc = db.get(KnowledgeDocument, document_id)
    if doc is None:
        raise KnowledgeDocumentNotFoundError(
            f"Knowledge document '{document_id}' was not found."
        )
    full_text = doc.extracted_text or ""
    truncated = len(full_text) > PREVIEW_MAX_CHARS
    preview = full_text[:PREVIEW_MAX_CHARS]
    return KnowledgeDocumentPreviewResponse(
        id=doc.id,
        title=doc.title,
        status=KnowledgeDocumentStatus(doc.status),
        version=doc.version,
        chunk_count=doc.chunk_count,
        total_characters=len(full_text),
        truncated=truncated,
        preview_text=preview,
    )


def update_knowledge_document_metadata(
    db: Session,
    *,
    document_id: str,
    payload: UpdateKnowledgeDocumentRequest,
    acting_admin: User,
) -> KnowledgeActionResponse:
    """Update title, description, or category for an existing Knowledge Base document."""
    doc = db.get(KnowledgeDocument, document_id)
    if doc is None:
        raise KnowledgeDocumentNotFoundError(
            f"Knowledge document '{document_id}' was not found."
        )
    doc.title = payload.title.strip()
    doc.description = (
        payload.description.strip()
        if payload.description and payload.description.strip()
        else None
    )
    doc.category = payload.category.value if payload.category else None
    doc.updated_at = _utc_now()
    _record_audit(
        db,
        document_id=doc.id,
        actor_id=acting_admin.id,
        action="UPDATED",
        details=f"Updated metadata for '{doc.title}'.",
    )
    db.commit()
    db.refresh(doc)

    creator = db.get(User, doc.created_by_id)
    return KnowledgeActionResponse(
        message="Document details updated.",
        document=_to_document_item(doc, creator_name=creator.name if creator else None),
    )


def publish_knowledge_document(
    db: Session,
    *,
    document_id: str,
    acting_admin: User,
) -> KnowledgeActionResponse:
    """Publish a successfully indexed document so Agents can retrieve from it."""
    doc = db.get(KnowledgeDocument, document_id)
    if doc is None:
        raise KnowledgeDocumentNotFoundError(
            f"Knowledge document '{document_id}' was not found."
        )

    if doc.status in {
        KnowledgeDocumentStatus.PROCESSING.value,
        KnowledgeDocumentStatus.FAILED.value,
    }:
        raise KnowledgeLifecycleError(
            "Only successfully indexed documents can be published. Retry indexing first."
        )

    chunk_cnt = (
        db.scalar(
            select(func.count())
            .select_from(KnowledgeChunk)
            .where(
                KnowledgeChunk.document_id == doc.id,
                KnowledgeChunk.document_version == doc.version,
            )
        )
        or 0
    )
    if chunk_cnt <= 0:
        raise KnowledgeLifecycleError(
            "Document has no active indexed chunks and cannot be published."
        )

    now = _utc_now()
    doc.status = KnowledgeDocumentStatus.PUBLISHED.value
    doc.published_version = doc.version
    doc.published_at = now
    doc.updated_at = now
    _record_audit(
        db,
        document_id=doc.id,
        actor_id=acting_admin.id,
        action="PUBLISHED",
        details=f"Published version {doc.version} ({chunk_cnt} chunks).",
    )
    db.commit()
    db.refresh(doc)

    logger.info(
        "Knowledge document published: doc_id=%s actor_id=%s version=%s",
        doc.id,
        acting_admin.id,
        doc.version,
    )
    creator = db.get(User, doc.created_by_id)
    return KnowledgeActionResponse(
        message=f"Published '{doc.title}' to the Knowledge Base.",
        document=_to_document_item(doc, creator_name=creator.name if creator else None),
    )


def archive_knowledge_document(
    db: Session,
    *,
    document_id: str,
    acting_admin: User,
) -> KnowledgeActionResponse:
    """Archive a document and immediately exclude it from Agent retrieval."""
    doc = db.get(KnowledgeDocument, document_id)
    if doc is None:
        raise KnowledgeDocumentNotFoundError(
            f"Knowledge document '{document_id}' was not found."
        )

    doc.status = KnowledgeDocumentStatus.ARCHIVED.value
    doc.published_version = None
    doc.updated_at = _utc_now()
    _record_audit(
        db,
        document_id=doc.id,
        actor_id=acting_admin.id,
        action="ARCHIVED",
        details=f"Archived '{doc.title}'.",
    )
    db.commit()
    db.refresh(doc)

    logger.info(
        "Knowledge document archived: doc_id=%s actor_id=%s",
        doc.id,
        acting_admin.id,
    )
    creator = db.get(User, doc.created_by_id)
    return KnowledgeActionResponse(
        message=f"Archived '{doc.title}'. It is no longer used for retrieval.",
        document=_to_document_item(doc, creator_name=creator.name if creator else None),
    )


def delete_knowledge_document(
    db: Session,
    *,
    document_id: str,
    acting_admin: User,
    settings: Settings,
) -> KnowledgeDeleteResponse:
    """Delete a Knowledge Base document, its chunks, and stored source file safely."""
    doc = db.get(KnowledgeDocument, document_id)
    if doc is None:
        raise KnowledgeDocumentNotFoundError(
            f"Knowledge document '{document_id}' was not found."
        )

    storage_key = doc.storage_key
    doc_title = doc.title

    _record_audit(
        db,
        document_id=doc.id,
        actor_id=acting_admin.id,
        action="DELETED",
        details=f"Deleted '{doc_title}' (v{doc.version}).",
    )
    db.execute(
        delete(KnowledgeChunk).where(KnowledgeChunk.document_id == document_id)
    )
    db.execute(
        update(AIGenerationSource)
        .where(AIGenerationSource.knowledge_document_id == document_id)
        .values(knowledge_document_id=None)
    )
    db.delete(doc)
    db.commit()

    _delete_stored_file(settings, storage_key)
    logger.info(
        "Knowledge document deleted: doc_id=%s actor_id=%s",
        document_id,
        acting_admin.id,
    )
    return KnowledgeDeleteResponse(
        message=f"Deleted '{doc_title}' and its indexed chunks.",
        document_id=document_id,
    )
