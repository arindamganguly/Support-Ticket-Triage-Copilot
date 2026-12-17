from dataclasses import dataclass
import json
import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument
from app.services.embedding_service import EmbeddingProvider


@dataclass(frozen=True)
class RetrievedChunkMatch:
    """A published Knowledge Base chunk matched above relevance threshold."""

    document_id: str
    title: str
    category: str | None
    chunk_id: str
    chunk_index: int
    page_number: int | None
    section_title: str | None
    content: str
    excerpt: str
    score: float
    embedding_provider: str


def build_excerpt(content: str, max_length: int = 260) -> str:
    """Build a compact single-line excerpt for source citations."""
    collapsed = " ".join(content.split())
    if len(collapsed) <= max_length:
        return collapsed
    return collapsed[: max_length - 1].rstrip() + "..."


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute exact cosine similarity between two equal-length float vectors."""
    if not vec_a or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a <= 1e-12 or norm_b <= 1e-12:
        return 0.0
    return max(-1.0, min(1.0, dot / (norm_a * norm_b)))


def search_published_chunks_by_vector(
    db: Session,
    *,
    query_vector: list[float],
    top_k: int,
    similarity_threshold: float,
    category: str | None = None,
) -> list[RetrievedChunkMatch]:
    """Search ONLY PUBLISHED documents' active published_version chunks matching vector dimension."""
    if not query_vector:
        return []

    expected_dim = len(query_vector)
    stmt = (
        select(KnowledgeChunk, KnowledgeDocument)
        .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
        .where(
            KnowledgeDocument.status == "PUBLISHED",
            KnowledgeDocument.published_version.is_not(None),
            KnowledgeChunk.document_version == KnowledgeDocument.published_version,
            KnowledgeChunk.embedding_dim == expected_dim,
        )
    )
    if category and category.strip():
        stmt = stmt.where(KnowledgeDocument.category == category.strip())

    rows = db.execute(stmt).all()
    scored: list[RetrievedChunkMatch] = []

    for chunk, doc in rows:
        try:
            chunk_vec = json.loads(chunk.embedding_json)
        except (ValueError, TypeError):
            continue
        if not isinstance(chunk_vec, list) or len(chunk_vec) != expected_dim:
            continue

        score = cosine_similarity(query_vector, [float(x) for x in chunk_vec])
        if score >= similarity_threshold:
            scored.append(
                RetrievedChunkMatch(
                    document_id=doc.id,
                    title=doc.title,
                    category=doc.category,
                    chunk_id=chunk.id,
                    chunk_index=chunk.chunk_index,
                    page_number=chunk.page_number,
                    section_title=chunk.section_title,
                    content=chunk.content,
                    excerpt=build_excerpt(chunk.content),
                    score=round(score, 4),
                    embedding_provider=chunk.embedding_provider,
                )
            )

    scored.sort(key=lambda item: (-item.score, item.chunk_index, item.document_id))
    return scored[:top_k]


async def search_published_knowledge(
    db: Session,
    *,
    query_text: str,
    settings: Settings,
    embedding_provider: EmbeddingProvider,
    top_k: int | None = None,
    similarity_threshold: float | None = None,
    category: str | None = None,
) -> list[RetrievedChunkMatch]:
    """Embed query_text and return ranked matches from published Knowledge Base chunks."""
    cleaned = query_text.strip()
    if not cleaned:
        return []

    resolved_top_k = top_k if top_k is not None else settings.knowledge_retrieval_top_k
    resolved_threshold = (
        similarity_threshold
        if similarity_threshold is not None
        else (
            settings.knowledge_similarity_threshold
            if settings.knowledge_similarity_threshold is not None
            else embedding_provider.default_similarity_threshold
        )
    )

    query_vector = await embedding_provider.embed_query(cleaned)
    return search_published_chunks_by_vector(
        db=db,
        query_vector=query_vector,
        top_k=resolved_top_k,
        similarity_threshold=resolved_threshold,
        category=category,
    )
