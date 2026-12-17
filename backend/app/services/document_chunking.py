from dataclasses import dataclass
import math
import re

from app.services.document_extraction import ExtractedDocument


@dataclass(frozen=True)
class ChunkCandidate:
    """Single overlapping text chunk ready for embedding and persistence."""

    chunk_index: int
    content: str
    token_estimate: int
    page_number: int | None = None
    section_title: str | None = None


def estimate_tokens(text: str) -> int:
    """Approximate token count cleanly without requiring external tokenizer binaries."""
    stripped = text.strip()
    if not stripped:
        return 0
    words = len(stripped.split())
    char_est = math.ceil(len(stripped) / 4)
    return max(words, char_est)


def _split_oversized_block(text: str, max_tokens: int) -> list[str]:
    """Split a single long paragraph on sentence or word boundaries."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    if len(sentences) <= 1:
        words = text.split()
        max_words = max(25, int(max_tokens * 0.75))
        pieces: list[str] = []
        for idx in range(0, len(words), max_words):
            pieces.append(" ".join(words[idx : idx + max_words]))
        return pieces

    pieces = []
    current: list[str] = []
    current_tokens = 0
    for sentence in sentences:
        s_tokens = estimate_tokens(sentence)
        if s_tokens > max_tokens:
            if current:
                pieces.append(" ".join(current))
                current = []
                current_tokens = 0
            pieces.extend(_split_oversized_block(sentence, max_tokens=max_tokens))
            continue

        if current and current_tokens + s_tokens > max_tokens:
            pieces.append(" ".join(current))
            current = [sentence]
            current_tokens = s_tokens
        else:
            current.append(sentence)
            current_tokens += s_tokens

    if current:
        pieces.append(" ".join(current))
    return pieces


def _tail_overlap_text(text: str, overlap_tokens: int) -> str:
    """Return trailing overlap text up to approximately overlap_tokens."""
    if overlap_tokens <= 0:
        return ""
    words = text.split()
    if not words:
        return ""
    # Rough conversion: ~0.75 words per token
    target_words = max(1, min(len(words), int(overlap_tokens * 0.75)))
    return " ".join(words[-target_words:])


def chunk_extracted_document(
    document: ExtractedDocument,
    *,
    chunk_size: int = 700,
    chunk_overlap: int = 100,
) -> list[ChunkCandidate]:
    """Split an extracted document into overlapping chunks preserving page and heading metadata."""
    safe_chunk_size = max(100, chunk_size)
    safe_overlap = max(0, min(chunk_overlap, safe_chunk_size // 2))

    # Build atomic paragraph units with their page_number and section_title
    units: list[tuple[str, int | None, str | None]] = []
    for segment in document.segments:
        raw_paragraphs = [p.strip() for p in re.split(r"\n\s*\n", segment.text) if p.strip()]
        for para in raw_paragraphs:
            if estimate_tokens(para) > safe_chunk_size:
                for sub in _split_oversized_block(para, max_tokens=safe_chunk_size):
                    units.append((sub, segment.page_number, segment.section_title))
            else:
                units.append((para, segment.page_number, segment.section_title))

    if not units:
        return []

    chunks: list[ChunkCandidate] = []
    current_parts: list[str] = []
    current_tokens = 0
    current_page: int | None = units[0][1]
    current_section: str | None = units[0][2]

    def _emit_chunk() -> str:
        content = "\n\n".join(current_parts).strip()
        if not content:
            return ""
        chunks.append(
            ChunkCandidate(
                chunk_index=len(chunks),
                content=content,
                token_estimate=estimate_tokens(content),
                page_number=current_page,
                section_title=current_section,
            )
        )
        return content

    for unit_text, unit_page, unit_section in units:
        unit_tokens = estimate_tokens(unit_text)
        section_changed = (
            unit_section is not None
            and current_section is not None
            and unit_section != current_section
            and current_tokens > 0
        )
        exceeds_size = current_parts and (current_tokens + unit_tokens > safe_chunk_size)

        if exceeds_size or section_changed:
            prev_content = _emit_chunk()
            overlap = (
                ""
                if section_changed
                else _tail_overlap_text(prev_content, safe_overlap)
            )
            current_parts = [overlap, unit_text] if overlap else [unit_text]
            current_tokens = estimate_tokens("\n\n".join(current_parts))
            current_page = unit_page
            current_section = unit_section
        else:
            if not current_parts:
                current_page = unit_page
                current_section = unit_section
            current_parts.append(unit_text)
            current_tokens += unit_tokens

    if current_parts:
        _emit_chunk()

    return chunks
