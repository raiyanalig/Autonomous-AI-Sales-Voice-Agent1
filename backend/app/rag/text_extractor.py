"""Text extraction utilities for uploaded PDF and TXT knowledge documents."""

import io
from pathlib import Path
import re

from fastapi import HTTPException, status
from pypdf import PdfReader

from app.core.config import settings

ALLOWED_EXTENSIONS = frozenset({".pdf", ".txt"})


def _normalize_extracted_text(raw_text: str) -> str:
    """Collapse excessive whitespace while preserving paragraph breaks."""
    cleaned = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def extract_text_from_upload(filename: str, content_bytes: bytes) -> tuple[str, str]:
    """Validate an uploaded PDF/TXT file and extract clean plain text.

    Returns:
        (file_type, extracted_text) where file_type is 'pdf' or 'txt'.
    """
    safe_name = Path(filename or "").name.strip()
    if not safe_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must include a valid filename.",
        )

    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Only .pdf and .txt documents are supported.",
        )

    if not content_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if len(content_bytes) > settings.RAG_MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"File exceeds maximum allowed size of "
                f"{settings.RAG_MAX_FILE_SIZE_BYTES} bytes."
            ),
        )

    if ext == ".txt":
        try:
            decoded = content_bytes.decode("utf-8")
        except UnicodeDecodeError:
            decoded = content_bytes.decode("latin-1", errors="ignore")
        text = _normalize_extracted_text(decoded)
        if not text:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="TXT document contains no readable text.",
            )
        return "txt", text

    # PDF extraction via pypdf
    try:
        reader = PdfReader(io.BytesIO(content_bytes))
        pages_text = [page.extract_text() or "" for page in reader.pages]
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Unable to parse PDF document. Ensure it is a valid non-encrypted PDF.",
        ) from exc

    text = _normalize_extracted_text("\n\n".join(pages_text))
    if not text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="PDF document contains no extractable text.",
        )
    return "pdf", text
