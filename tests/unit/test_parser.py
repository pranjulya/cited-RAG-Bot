from __future__ import annotations

from io import BytesIO

import pytest
from tests.pdf_fixtures import (
    CORRUPT_PDF,
    TWO_PAGE_PDF,
    make_blank_pdf,
    make_compressed_text_pdf,
    make_password_pdf,
    make_text_pdf,
)

from cited_rag.adapters.parser import create_document_parser
from cited_rag.adapters.parser.budget import MAX_EXTRACTED_CHARS, MAX_PDF_PAGES
from cited_rag.adapters.parser.pypdf import PypdfDocumentParser
from cited_rag.domain.exceptions import (
    CorruptPdfError,
    EmptyExtractionError,
    ExtractionBudgetExceededError,
    PasswordProtectedPdfError,
    PermanentIngestionError,
)
from cited_rag.domain.parser import ParsedPage, normalize_page_text
from cited_rag.ports.parser import DocumentParser


def test_normalize_keeps_line_breaks_and_collapses_spaces() -> None:
    assert normalize_page_text("  hello   world  \n\n  next\tline  ") == "hello world\nnext line"


def test_parser_factory_rejects_unknown_backend() -> None:
    with pytest.raises(ValueError, match="unsupported parser backend"):
        create_document_parser("unstructured")


def _assert_contract(parser: DocumentParser) -> None:
    assert parser.name
    assert hasattr(parser, "parse")


@pytest.mark.asyncio
async def test_pypdf_parser_preserves_page_order_and_identity() -> None:
    parser = PypdfDocumentParser()
    _assert_contract(parser)
    pages = await parser.parse(BytesIO(TWO_PAGE_PDF))
    assert [page.page_number for page in pages] == [1, 2]
    assert "alpha-page-one" in pages[0].normalized_text
    assert "beta-page-two" in pages[1].normalized_text
    assert pages[0].metadata["parser"] == "pypdf"
    assert all(isinstance(page, ParsedPage) for page in pages)


@pytest.mark.asyncio
async def test_pypdf_parser_rejects_corrupt_pdf() -> None:
    parser = PypdfDocumentParser()
    with pytest.raises(CorruptPdfError) as exc:
        await parser.parse(BytesIO(CORRUPT_PDF))
    assert exc.value.failure_code == "PDF_PARSE_FAILED"


@pytest.mark.asyncio
async def test_pypdf_parser_rejects_password_protected_pdf() -> None:
    parser = PypdfDocumentParser()
    with pytest.raises(PasswordProtectedPdfError) as exc:
        await parser.parse(BytesIO(make_password_pdf()))
    assert exc.value.failure_code == "PDF_PASSWORD_PROTECTED"


@pytest.mark.asyncio
async def test_pypdf_parser_rejects_extraction_empty_pdf() -> None:
    parser = PypdfDocumentParser()
    with pytest.raises(EmptyExtractionError) as exc:
        await parser.parse(BytesIO(make_blank_pdf()))
    assert exc.value.failure_code == "PDF_UNSUPPORTED"
    message = str(exc.value)
    assert "scanned" in message.lower() or "image-only" in message.lower()
    assert "ocr" in message.lower()


def test_empty_extraction_message_mentions_scanned_pages_and_no_ocr() -> None:
    error = EmptyExtractionError()
    assert error.failure_code == "PDF_UNSUPPORTED"
    assert "scanned" in str(error).lower() or "image-only" in str(error).lower()
    assert "ocr" in str(error).lower()


@pytest.mark.asyncio
@pytest.mark.docling
async def test_docling_parser_contract_when_installed() -> None:
    pytest.importorskip("docling")
    parser = create_document_parser("docling")
    _assert_contract(parser)
    pages = await parser.parse(BytesIO(TWO_PAGE_PDF))
    assert [page.page_number for page in pages] == [1, 2]
    assert "alpha-page-one" in pages[0].normalized_text
    assert "beta-page-two" in pages[1].normalized_text
    assert pages[0].metadata["parser"] == "docling"


@pytest.mark.asyncio
async def test_pypdf_parser_rejects_highly_compressible_text_over_char_budget() -> None:
    # `VACATION ` plus 300_000 A's is a few hundred Flate bytes and expands
    # to 300_009 extracted characters.
    text = "VACATION " + ("A" * 300_000)
    pdf = make_compressed_text_pdf(text)
    assert len(text) == 300_009
    assert len(text) > MAX_EXTRACTED_CHARS
    assert len(pdf) < 2_000
    parser = PypdfDocumentParser()
    with pytest.raises(ExtractionBudgetExceededError) as exc:
        await parser.parse(BytesIO(pdf))
    assert isinstance(exc.value, PermanentIngestionError)
    assert exc.value.failure_code == "PDF_TOO_LARGE"
    assert "VACATION" not in str(exc.value)
    assert "AAAA" not in str(exc.value)


@pytest.mark.asyncio
async def test_pypdf_parser_accepts_compressed_text_at_char_budget() -> None:
    text = "A" * MAX_EXTRACTED_CHARS
    pages = await PypdfDocumentParser().parse(BytesIO(make_compressed_text_pdf(text)))
    assert len(pages) == 1
    assert pages[0].raw_text == text
    assert pages[0].normalized_text == text


@pytest.mark.asyncio
async def test_pypdf_parser_rejects_pdf_over_page_budget() -> None:
    parser = PypdfDocumentParser()
    with pytest.raises(ExtractionBudgetExceededError) as exc:
        await parser.parse(BytesIO(make_text_pdf(["word"] * (MAX_PDF_PAGES + 1))))
    assert isinstance(exc.value, PermanentIngestionError)
    assert exc.value.failure_code == "PDF_TOO_LARGE"


@pytest.mark.asyncio
async def test_pypdf_parser_rejects_blank_pdf_over_page_budget_as_too_large() -> None:
    parser = PypdfDocumentParser()
    with pytest.raises(ExtractionBudgetExceededError) as exc:
        await parser.parse(BytesIO(make_text_pdf([""] * (MAX_PDF_PAGES + 1))))
    assert exc.value.failure_code == "PDF_TOO_LARGE"


@pytest.mark.asyncio
async def test_pypdf_parser_accepts_pdf_at_page_budget() -> None:
    pages = await PypdfDocumentParser().parse(BytesIO(make_text_pdf(["word"] * MAX_PDF_PAGES)))
    assert [page.page_number for page in pages] == list(range(1, MAX_PDF_PAGES + 1))
    assert all(page.normalized_text == "word" for page in pages)
