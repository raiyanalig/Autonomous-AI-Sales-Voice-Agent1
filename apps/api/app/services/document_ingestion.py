"""Document text extraction and chunking for the knowledge base (Phase 9).

This module is deliberately pure: it has no database or storage dependencies and
only works on bytes -> text -> chunks. Keeping it pure makes the PDF/DOCX/TXT
and chunking behaviour trivially testable without PostgreSQL or Redis.

Supported inputs:
* PDF   (``pypdf``)
* DOCX  (``python-docx``)
* TXT / plain text (utf-8)

Extensions are matched by MIME type and/or filename. Extraction failures raise
``DocumentExtractionError`` so the caller can mark a document as ``error``
rather than crashing the request.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

from app.core.errors import ServiceError


class DocumentExtractionError(ServiceError):
    status_code = 422
    default_message = "The document could not be read or extracted."


@dataclass(frozen=True)
class ExtractedDocument:
    """Normalized text plus optional page hints for a source file."""

    text: str
    page_count: int | None = None

    @property
    def is_empty(self) -> bool:
        return not self.text.strip()


# MIME types we accept for uploads.
ALLOWED_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    }
)

_ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}


def normalize_filename(content_type: str, original_name: str) -> str:
    """Return a cleaned, safe representation of the uploaded file name."""
    name = (original_name or "").strip()
    base = name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    return base[:255]


def allowed_content_type(content_type: str) -> bool:
    return (content_type or "").strip().lower() in ALLOWED_CONTENT_TYPES


def extension_for(content_type: str) -> str:
    content_type = (content_type or "").strip().lower()
    if content_type == "application/pdf":
        return "pdf"
    if content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return "docx"
    return "txt"


def extract_text(content: bytes, content_type: str) -> ExtractedDocument:
    """Extract plain text from raw file bytes by content type."""
    resolved = (content_type or "").strip().lower()
    if resolved == "application/pdf":
        return _extract_pdf(content)
    if resolved == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return _extract_docx(content)
    if resolved == "text/plain":
        return _extract_txt(content)
    raise DocumentExtractionError(f"Unsupported content type: {content_type}")


def _extract_pdf(content: bytes) -> ExtractedDocument:
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        pages: list[str] = []
        for page in reader.pages:
            pages.append(page.extract_text() or "")
        return ExtractedDocument(text="\n\n".join(pages), page_count=len(pages))
    except DocumentExtractionError:
        raise
    except Exception as exc:  # pypdf raises a variety of reader errors
        raise DocumentExtractionError(f"PDF extraction failed: {exc}") from exc


def _extract_docx(content: bytes) -> ExtractedDocument:
    try:
        import docx

        document = docx.Document(io.BytesIO(content))
        parts = [paragraph.text for paragraph in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text for cell in row.cells))
        return ExtractedDocument(text="\n".join(parts))
    except DocumentExtractionError:
        raise
    except Exception as exc:
        raise DocumentExtractionError(f"DOCX extraction failed: {exc}") from exc


def _extract_txt(content: bytes) -> ExtractedDocument:
    try:
        return ExtractedDocument(text=content.decode("utf-8"))
    except UnicodeDecodeError as exc:
        raise DocumentExtractionError("Text file must be UTF-8 encoded.") from exc


def clean_text(text: str) -> str:
    """Collapse whitespace while preserving paragraph breaks and page breaks."""
    lines: list[str] = []
    for raw_line in text.splitlines():
        line = " ".join(raw_line.split())
        lines.append(line)
    cleaned = "\n".join(lines)
    # Collapse three or more consecutive blank lines into a single break.
    while "\n\n\n" in cleaned:
        cleaned = cleaned.replace("\n\n\n", "\n\n")
    return cleaned.strip()


def chunk_text(text: str, *, chunk_size: int, chunk_overlap: int) -> list[str]:
    """Split cleaned text into overlapping chunks on word boundaries.

    Each chunk is at most ``chunk_size`` characters. ``chunk_overlap`` trailing
    characters from the previous chunk are carried into the start of the next
    one so context is preserved across boundaries.
    """
    if not text or chunk_size <= 0:
        return []
    overlap = max(0, min(chunk_overlap, chunk_size - 1))
    words = text.split()
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for word in words:
        room = chunk_size - current_len
        # A single word longer than chunk_size must still fit on its own line.
        if current and (len(word) + (1 if current else 0)) > room:
            chunks.append(" ".join(current))
            current = _overlap_tail(chunks[-1], overlap)
            current_len = sum(len(w) + 1 for w in current) - 1 if current else 0
        current.append(word)
        current_len = sum(len(w) + 1 for w in current) - 1

    if current:
        chunks.append(" ".join(current))
    return chunks


def _overlap_tail(previous_chunk: str, overlap: int) -> list[str]:
    """Return the trailing words of ``previous_chunk`` up to ``overlap`` chars."""
    if overlap <= 0:
        return []
    tail: list[str] = []
    total = 0
    for word in reversed(previous_chunk.split()):
        addition = len(word) + 1
        if total + addition > overlap:
            break
        tail.insert(0, word)
        total += addition
    return tail
