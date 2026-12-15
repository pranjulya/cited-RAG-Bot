from __future__ import annotations

from cited_rag.domain.exceptions import ExtractionBudgetExceededError

# pypdf stops one Flate stream at 75_000_000 decoded bytes. The upload cap is on
# compressed bytes, so a small repetitive PDF can still expand far past what we
# should write to Postgres. These limits sit well under that stream cap.
MAX_PDF_PAGES = 100
MAX_EXTRACTED_CHARS = 200_000


def enforce_page_budget(page_count: int) -> None:
    if page_count > MAX_PDF_PAGES:
        raise ExtractionBudgetExceededError(f"PDF has {page_count} pages; limit is {MAX_PDF_PAGES}")


def enforce_extracted_char_budget(extracted_chars: int) -> None:
    if extracted_chars > MAX_EXTRACTED_CHARS:
        raise ExtractionBudgetExceededError(
            f"PDF extracted {extracted_chars} characters; limit is {MAX_EXTRACTED_CHARS}"
        )
