from dataclasses import dataclass
import io
from pathlib import Path
import re
from zipfile import BadZipFile

import docx
from pypdf import PdfReader
from pypdf.errors import PdfReadError

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

ACCEPTED_MIME_TYPES: dict[str, set[str]] = {
    ".pdf": {"application/pdf", "application/x-pdf"},
    ".txt": {"text/plain", "application/octet-stream", ""},
    ".md": {"text/markdown", "text/x-markdown", "text/plain", "application/octet-stream", ""},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
        "",
    },
}

MIN_MEANINGFUL_CHARS = 15


class DocumentValidationError(Exception):
    """Raised when an uploaded document violates file type, size, or safety checks."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        self.status_code = status_code
        super().__init__(message)


class DocumentExtractionError(Exception):
    """Raised when text cannot be safely or meaningfully extracted from a valid upload."""


@dataclass(frozen=True)
class ExtractedSegment:
    """Extracted text segment with optional page number and section heading metadata."""

    text: str
    page_number: int | None = None
    section_title: str | None = None


@dataclass(frozen=True)
class ExtractedDocument:
    """Normalized full text and structured page/section segments for chunking."""

    segments: list[ExtractedSegment]
    full_text: str
    detected_mime: str
    original_filename: str


def sanitize_original_filename(filename: str | None) -> str:
    """Strip directory components and unsafe control characters from an uploaded filename."""
    raw = (filename or "").replace("\\", "/").split("/")[-1].strip()
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", raw)
    if not cleaned:
        raise DocumentValidationError("A valid filename is required.", status_code=400)
    return cleaned[:255]


def validate_upload_metadata(
    *,
    filename: str | None,
    content_type: str | None,
    raw_bytes: bytes,
    max_bytes: int,
) -> tuple[str, str, str]:
    """Validate extension, declared MIME type, file size, and basic magic signatures."""
    safe_name = sanitize_original_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentValidationError(
            "Unsupported file type. Allowed formats: PDF (.pdf), TXT (.txt), Markdown (.md), and DOCX (.docx).",
            status_code=415,
        )

    if len(raw_bytes) == 0:
        raise DocumentValidationError(
            "Uploaded file is empty. Please upload a document containing text.",
            status_code=400,
        )

    if len(raw_bytes) > max_bytes:
        max_mb = max(1, round(max_bytes / (1024 * 1024)))
        raise DocumentValidationError(
            f"File exceeds the maximum allowed size of {max_mb} MB.",
            status_code=413,
        )

    normalized_mime = (content_type or "").split(";")[0].strip().lower()
    if normalized_mime and normalized_mime not in ACCEPTED_MIME_TYPES[ext]:
        raise DocumentValidationError(
            f"Content type '{normalized_mime}' does not match the '{ext}' file extension.",
            status_code=415,
        )

    # Validate magic bytes / binary safety so disguised executables or archives fail early
    if ext == ".pdf":
        if b"%PDF-" not in raw_bytes[:1024]:
            raise DocumentValidationError(
                "The uploaded file does not appear to be a valid PDF document.",
                status_code=400,
            )
    elif ext == ".docx":
        if not raw_bytes.startswith(b"PK\x03\x04"):
            raise DocumentValidationError(
                "The uploaded file does not appear to be a valid DOCX document.",
                status_code=400,
            )
    else:
        if b"\x00" in raw_bytes:
            raise DocumentValidationError(
                "Binary content is not allowed in plain text or Markdown uploads.",
                status_code=400,
            )

    return safe_name, ext, ALLOWED_EXTENSIONS[ext]


def normalize_extracted_text(text: str) -> str:
    """Remove unusable control characters and excessive blank lines while preserving paragraphs."""
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
    # Remove ASCII control characters except newline and tab
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", cleaned)
    # Collapse horizontal whitespace on each line
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in cleaned.split("\n")]
    joined = "\n".join(lines)
    # Preserve paragraph breaks while collapsing 3+ newlines
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined.strip()


def _has_meaningful_text(text: str) -> bool:
    alnum_chars = sum(1 for ch in text if ch.isalnum())
    return alnum_chars >= MIN_MEANINGFUL_CHARS


def _extract_pdf_segments(raw_bytes: bytes) -> list[ExtractedSegment]:
    try:
        reader = PdfReader(io.BytesIO(raw_bytes), strict=False)
    except (PdfReadError, Exception) as exc:
        raise DocumentExtractionError(
            "Unable to read PDF file. The document appears malformed or corrupted."
        ) from exc

    if reader.is_encrypted:
        raise DocumentExtractionError(
            "Encrypted or password-protected PDF files are not supported. Remove password protection and re-upload."
        )

    if len(reader.pages) == 0:
        raise DocumentExtractionError("The uploaded PDF contains no pages.")

    segments: list[ExtractedSegment] = []
    for page_idx, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception as exc:
            raise DocumentExtractionError(
                f"Failed to extract text from PDF page {page_idx}."
            ) from exc
        normalized = normalize_extracted_text(page_text)
        if normalized:
            segments.append(
                ExtractedSegment(text=normalized, page_number=page_idx, section_title=None)
            )

    combined = "\n\n".join(seg.text for seg in segments)
    if not _has_meaningful_text(combined):
        raise DocumentExtractionError(
            "No selectable text could be extracted from this PDF. Scanned or image-only PDFs are not supported because OCR is not enabled in Day 9."
        )
    return segments


def _extract_docx_segments(raw_bytes: bytes) -> list[ExtractedSegment]:
    try:
        document = docx.Document(io.BytesIO(raw_bytes))
    except (BadZipFile, Exception) as exc:
        raise DocumentExtractionError(
            "Unable to read DOCX file. The document appears malformed or corrupted."
        ) from exc

    segments: list[ExtractedSegment] = []
    current_heading: str | None = None
    buffer_lines: list[str] = []

    def _flush_buffer() -> None:
        nonlocal buffer_lines
        if buffer_lines:
            joined = normalize_extracted_text("\n\n".join(buffer_lines))
            if joined:
                segments.append(
                    ExtractedSegment(
                        text=joined,
                        page_number=None,
                        section_title=current_heading,
                    )
                )
            buffer_lines = []

    for paragraph in document.paragraphs:
        text = normalize_extracted_text(paragraph.text)
        if not text:
            continue
        style_name = (paragraph.style.name if paragraph.style else "") or ""
        if style_name.lower().startswith("heading"):
            _flush_buffer()
            current_heading = text[:255]
            buffer_lines.append(text)
        else:
            buffer_lines.append(text)

    for table in document.tables:
        for row in table.rows:
            cells = [normalize_extracted_text(cell.text) for cell in row.cells]
            non_empty = [c for c in cells if c]
            if non_empty:
                buffer_lines.append(" | ".join(non_empty))

    _flush_buffer()

    combined = "\n\n".join(seg.text for seg in segments)
    if not _has_meaningful_text(combined):
        raise DocumentExtractionError(
            "No meaningful text was found inside the uploaded DOCX document."
        )
    return segments


def _extract_text_or_markdown_segments(raw_bytes: bytes, ext: str) -> list[ExtractedSegment]:
    try:
        decoded = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DocumentExtractionError(
            "Text or Markdown files must be UTF-8 encoded."
        ) from exc

    normalized = normalize_extracted_text(decoded)
    if not _has_meaningful_text(normalized):
        raise DocumentExtractionError(
            "The uploaded document does not contain enough meaningful text to index."
        )

    if ext != ".md":
        return [ExtractedSegment(text=normalized, page_number=None, section_title=None)]

    # Split Markdown cleanly by ATX headings (# / ## / ###) so section titles carry into chunks
    segments: list[ExtractedSegment] = []
    current_heading: str | None = None
    current_lines: list[str] = []

    for line in normalized.split("\n"):
        heading_match = re.match(r"^(#{1,4})\s+(.+)$", line)
        if heading_match:
            if current_lines:
                body = normalize_extracted_text("\n".join(current_lines))
                if body:
                    segments.append(
                        ExtractedSegment(
                            text=body,
                            page_number=None,
                            section_title=current_heading,
                        )
                    )
                current_lines = []
            current_heading = heading_match.group(2).strip()[:255]
            current_lines.append(line)
        else:
            current_lines.append(line)

    if current_lines:
        body = normalize_extracted_text("\n".join(current_lines))
        if body:
            segments.append(
                ExtractedSegment(
                    text=body,
                    page_number=None,
                    section_title=current_heading,
                )
            )

    return segments or [ExtractedSegment(text=normalized, page_number=None, section_title=None)]


def extract_document_text(
    *,
    filename: str | None,
    content_type: str | None,
    raw_bytes: bytes,
    max_bytes: int,
) -> ExtractedDocument:
    """Validate an uploaded document and extract normalized text segments with metadata."""
    safe_name, ext, canonical_mime = validate_upload_metadata(
        filename=filename,
        content_type=content_type,
        raw_bytes=raw_bytes,
        max_bytes=max_bytes,
    )

    if ext == ".pdf":
        segments = _extract_pdf_segments(raw_bytes)
    elif ext == ".docx":
        segments = _extract_docx_segments(raw_bytes)
    else:
        segments = _extract_text_or_markdown_segments(raw_bytes, ext=ext)

    full_text = normalize_extracted_text("\n\n".join(seg.text for seg in segments))
    if not _has_meaningful_text(full_text):
        raise DocumentExtractionError(
            "Extracted text was empty or too short to index safely."
        )

    return ExtractedDocument(
        segments=segments,
        full_text=full_text,
        detected_mime=canonical_mime,
        original_filename=safe_name,
    )
