from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field, PrivateAttr


class KnowledgeDocumentStatus(str, Enum):
    """Lifecycle states for uploaded Knowledge Base documents."""

    PROCESSING = "PROCESSING"
    INDEXED = "INDEXED"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"
    ARCHIVED = "ARCHIVED"


class KnowledgeCategory(str, Enum):
    """Approved Knowledge Base document categories."""

    FAQ = "FAQ"
    PAYMENTS = "Payments"
    ACCOUNT = "Account"
    TECHNICAL = "Technical"
    POLICY = "Policy"
    OTHER = "Other"

    @classmethod
    def _missing_(cls, value: object) -> "KnowledgeCategory | None":
        if isinstance(value, str):
            lowered = value.strip().lower()
            for member in cls:
                if member.value.lower() == lowered:
                    return member
        return None


class KnowledgeDocumentItem(BaseModel):
    """Metadata summary of a Knowledge Base document."""

    id: str
    title: str
    description: str | None = None
    category: KnowledgeCategory | None = None
    original_filename: str
    mime_type: str
    file_size: int
    status: KnowledgeDocumentStatus
    version: int
    published_version: int | None = None
    chunk_count: int
    embedding_provider: str | None = None
    embedding_model: str | None = None
    created_by_id: str
    created_by_name: str | None = None
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None = None
    error_message: str | None = None


class KnowledgeDocumentListResponse(BaseModel):
    """Paginated list of Knowledge Base documents (Admin view)."""

    items: list[KnowledgeDocumentItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class KnowledgeDocumentPreviewResponse(BaseModel):
    """Safe extracted text preview and chunk metadata for Admin review."""

    id: str
    title: str
    status: KnowledgeDocumentStatus
    version: int
    chunk_count: int
    total_characters: int
    truncated: bool
    preview_text: str


class UpdateKnowledgeDocumentRequest(BaseModel):
    """Validated metadata update payload for an existing Knowledge Base document."""

    title: str = Field(..., min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    category: KnowledgeCategory | None = None


class KnowledgeActionResponse(BaseModel):
    """Response returned after upload, metadata update, publish, archive, or reindex."""

    message: str
    document: KnowledgeDocumentItem


class KnowledgeDeleteResponse(BaseModel):
    """Response returned after safely deleting a Knowledge Base document and its vectors."""

    message: str
    document_id: str


class KnowledgeSearchResultItem(BaseModel):
    """Semantic search match from published Knowledge Base chunks."""

    document_id: str
    title: str
    category: str | None = None
    chunk_id: str
    chunk_index: int
    page_number: int | None = None
    section_title: str | None = None
    excerpt: str
    score: float


class KnowledgeSearchResponse(BaseModel):
    """Response returned by published Knowledge Base semantic search."""

    query: str
    total: int
    embedding_provider: str
    items: list[KnowledgeSearchResultItem]


class KnowledgeSourceReference(BaseModel):
    """Verified source citation supporting a RAG-grounded answer."""

    document_id: str
    title: str
    category: str | None = None
    chunk_id: str
    page_number: int | None = None
    section_title: str | None = None
    excerpt: str
    score: float | None = None
    document_version: int | None = None
    content_fingerprint: str | None = None
    retrieval_rank: int | None = None


class LLMRAGOutput(BaseModel):
    """Strict structured JSON schema expected from the LLM during RAG generation."""

    answer: str = Field(..., min_length=1, max_length=3500)
    grounded: bool
    insufficient_information: bool
    cited_chunk_ids: list[str] = Field(default_factory=list)
    agent_note: str | None = Field(default=None, max_length=800)


class KnowledgeAssistRequest(BaseModel):
    """Optional parameters for generating a ticket reply with or without Knowledge Base RAG."""

    reply_language: str | None = Field(default=None, max_length=16)
    use_knowledge_base: bool = Field(default=True)


class KnowledgeAssistResponse(BaseModel):
    """Source-grounded reply draft and citation metadata returned to Agents/Admins."""

    ticket_id: str | None = None
    ai_output_id: str | None = None
    answer: str
    grounded: bool
    insufficient_information: bool
    sources: list[KnowledgeSourceReference] = Field(default_factory=list)
    agent_note: str | None = None
    provider: str
    used_fallback: bool
    embedding_provider: str
    reply_language: str | None = None
    reply_language_name: str | None = None
    cross_language_note: str | None = None
    _failure_code: str | None = PrivateAttr(default=None)
