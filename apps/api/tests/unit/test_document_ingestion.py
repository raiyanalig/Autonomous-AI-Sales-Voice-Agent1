"""Unit tests for document text extraction, cleaning and chunking."""

from __future__ import annotations

import pytest

from app.services.document_ingestion import (
    DocumentExtractionError,
    ExtractedDocument,
    allowed_content_type,
    chunk_text,
    clean_text,
    extension_for,
    extract_text,
    normalize_filename,
)


class _FakePage:
    def __init__(self, text: str) -> None:
        self._text = text

    def extract_text(self) -> str:
        return self._text


class _FakeReader:
    def __init__(self, stream) -> None:  # noqa: ANN001
        self.pages = [_FakePage("page one content"), _FakePage("page two content")]


def test_extract_txt_decodes_utf8() -> None:
    result = extract_text("héllo world\nsecond line".encode(), "text/plain")
    assert result.text == "héllo world\nsecond line"
    assert result.page_count is None
    assert not result.is_empty


def test_extract_txt_rejects_non_utf8() -> None:
    with pytest.raises(DocumentExtractionError):
        extract_text(b"\xff\xfe\x00broken", "text/plain")


def test_extract_pdf_concatenates_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("pypdf.PdfReader", _FakeReader)
    result = extract_text(b"ignored", "application/pdf")
    assert isinstance(result, ExtractedDocument)
    assert "page one content" in result.text
    assert "page two content" in result.text
    assert result.page_count == 2


def test_extract_pdf_handles_missing_text(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Reader:
        def __init__(self, stream) -> None:  # noqa: ANN001
            self.pages = [_FakePage(None), _FakePage("with text")]

    monkeypatch.setattr("pypdf.PdfReader", _Reader)
    result = extract_text(b"ignored", "application/pdf")
    assert result.text == "\n\nwith text"


def test_extract_docx_uses_paragraphs_and_tables(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Cell:
        def __init__(self, text: str) -> None:
            self.text = text

    class _Row:
        cells = [_Cell("a"), _Cell("b")]

    class _Table:
        rows = [_Row()]

    class _Paragraph:
        def __init__(self, text: str) -> None:
            self.text = text

    class _Doc:
        paragraphs = [_Paragraph("hello"), _Paragraph("world")]
        tables = [_Table()]

    monkeypatch.setattr("docx.Document", lambda stream: _Doc())
    result = extract_text(
        b"ignored", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert "hello" in result.text
    assert "a | b" in result.text


def test_extract_unknown_type_raises() -> None:
    with pytest.raises(DocumentExtractionError):
        extract_text(b"data", "image/png")


def test_allowed_content_types() -> None:
    assert allowed_content_type("application/pdf")
    assert allowed_content_type("text/plain")
    assert allowed_content_type(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert not allowed_content_type("image/png")
    assert not allowed_content_type("")


def test_extension_for() -> None:
    assert extension_for("application/pdf") == "pdf"
    assert extension_for("text/plain") == "txt"
    assert extension_for("") == "txt"
    assert (
        extension_for("application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        == "docx"
    )


def test_normalize_filename_strips_paths() -> None:
    assert normalize_filename("application/pdf", "../evil/guide.pdf") == "guide.pdf"
    assert normalize_filename("text/plain", "C:\\\\temp\\\\notes.txt") == "notes.txt"


def test_clean_text_collapses_whitespace_and_blank_lines() -> None:
    dirty = "  hello\t\tworld  \n\n\n\n\nkeep   this\n\n\nend  "
    cleaned = clean_text(dirty)
    assert "hello world" in cleaned
    assert "keep this" in cleaned
    assert "\n\n\n" not in cleaned


def test_clean_text_empty() -> None:
    assert clean_text("   \n  ") == ""


def test_chunk_text_respects_size() -> None:
    text = " ".join(f"word{i}" for i in range(200))
    chunks = chunk_text(text, chunk_size=100, chunk_overlap=10)
    assert chunks
    for chunk in chunks:
        assert len(chunk) <= 100


def test_chunk_text_applies_overlap() -> None:
    # "word" repeated means overlap produces repeated words at boundaries.
    text = " ".join(["apple"] * 100)
    chunks = chunk_text(text, chunk_size=50, chunk_overlap=20)
    assert len(chunks) > 1
    # The second chunk begins with overlapping tokens from the first.
    assert chunks[1].startswith("apple apple")


def test_chunk_text_returns_single_chunk_for_short_text() -> None:
    assert chunk_text("tiny text", chunk_size=1000, chunk_overlap=50) == ["tiny text"]


def test_chunk_text_empty_and_bad_size() -> None:
    assert chunk_text("", chunk_size=100, chunk_overlap=10) == []
    assert chunk_text("hello", chunk_size=0, chunk_overlap=10) == []
