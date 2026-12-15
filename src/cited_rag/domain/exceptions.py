from __future__ import annotations


class DomainError(Exception):
    """Base class for domain-rule failures."""


class InvalidLifecycleTransitionError(DomainError):
    def __init__(self, current: str, target: str) -> None:
        self.current = current
        self.target = target
        super().__init__(f"invalid document-version transition {current} -> {target}")


class DuplicateIdentityError(DomainError):
    def __init__(self, message: str = "duplicate identifier rejected") -> None:
        super().__init__(message)


class DuplicateContentHashError(DomainError):
    def __init__(self, message: str = "content hash already exists in this collection") -> None:
        super().__init__(message)


class OptimisticConcurrencyError(DomainError):
    def __init__(self, message: str = "lifecycle update did not match expected status") -> None:
        super().__init__(message)


class InvalidPdfError(DomainError):
    def __init__(self, message: str = "file is not an accepted PDF") -> None:
        super().__init__(message)


class EmptyUploadError(DomainError):
    def __init__(self, message: str = "uploaded file is empty") -> None:
        super().__init__(message)


class PayloadTooLargeError(DomainError):
    def __init__(self, message: str = "uploaded file exceeds the configured size limit") -> None:
        super().__init__(message)


class StorageError(DomainError):
    def __init__(self, message: str = "object storage operation failed") -> None:
        super().__init__(message)


class QueueError(DomainError):
    def __init__(self, message: str = "ingestion queue operation failed") -> None:
        super().__init__(message)


class TransientIngestionError(DomainError):
    def __init__(self, message: str = "transient ingestion failure") -> None:
        super().__init__(message)


class PermanentIngestionError(DomainError):
    def __init__(
        self,
        message: str = "permanent ingestion failure",
        *,
        failure_code: str = "INGESTION_FAILED",
    ) -> None:
        self.failure_code = failure_code
        super().__init__(message)


class PdfParseError(PermanentIngestionError):
    def __init__(self, message: str, *, failure_code: str) -> None:
        super().__init__(message, failure_code=failure_code)


class CorruptPdfError(PdfParseError):
    def __init__(self, message: str = "PDF is corrupt or unreadable") -> None:
        super().__init__(message, failure_code="PDF_PARSE_FAILED")


class PasswordProtectedPdfError(PdfParseError):
    def __init__(self, message: str = "PDF is password-protected") -> None:
        super().__init__(message, failure_code="PDF_PASSWORD_PROTECTED")


class EmptyExtractionError(PdfParseError):
    def __init__(
        self,
        message: str = (
            "PDF has no extractable text (scanned or image-only pages); pypdf has no OCR"
        ),
    ) -> None:
        super().__init__(message, failure_code="PDF_UNSUPPORTED")


class ExtractionBudgetExceededError(PdfParseError):
    """Permanent failure: the PDF is readable but too large to store after extraction."""

    def __init__(
        self,
        message: str = "PDF exceeds the page or extracted-text budget",
    ) -> None:
        super().__init__(message, failure_code="PDF_TOO_LARGE")


class IngestionIntegrityError(PermanentIngestionError):
    def __init__(self, message: str = "ingestion provenance is inconsistent") -> None:
        super().__init__(message, failure_code="INGESTION_FAILED")


class DenseRetrievalError(DomainError):
    def __init__(self, message: str = "dense retrieval failed") -> None:
        self.failure_code = "DENSE_RETRIEVAL_ERROR"
        super().__init__(message)


class SparseRetrievalError(DomainError):
    def __init__(self, message: str = "sparse retrieval failed") -> None:
        self.failure_code = "SPARSE_RETRIEVAL_ERROR"
        super().__init__(message)


class HybridFusionError(DomainError):
    def __init__(self, message: str = "hybrid fusion failed") -> None:
        self.failure_code = "HYBRID_FUSION_ERROR"
        super().__init__(message)


class RerankerError(DomainError):
    def __init__(self, message: str = "reranker failed") -> None:
        self.failure_code = "RERANKER_ERROR"
        super().__init__(message)


class GenerationError(DomainError):
    def __init__(self, message: str = "generation failed") -> None:
        self.failure_code = "GENERATION_PROVIDER_ERROR"
        super().__init__(message)


class DecisionProviderError(DomainError):
    def __init__(self, message: str = "decision provider failed") -> None:
        self.failure_code = "DECISION_PROVIDER_ERROR"
        super().__init__(message)


class CitationValidationError(DomainError):
    def __init__(self, message: str = "citation validation failed") -> None:
        self.failure_code = "CITATION_VALIDATION_FAILED"
        super().__init__(message)
