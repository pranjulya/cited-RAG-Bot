from __future__ import annotations

import logging
from collections.abc import Collection as CollectionType
from uuid import UUID

from cited_rag.domain.enums import AnswerStatus
from cited_rag.domain.exceptions import CitationValidationError
from cited_rag.domain.lexical import content_tokens
from cited_rag.domain.models.citation import PublicCitation
from cited_rag.domain.models.evidence import EvidencePackage, EvidenceRecord
from cited_rag.domain.models.generation import Claim, GroundedGenerationResult
from cited_rag.observability.correlation import get_correlation_id
from cited_rag.observability.metrics import metrics

logger = logging.getLogger("cited_rag.citations")


def _claim_supported(claim: Claim, approved: dict[str, EvidenceRecord]) -> bool:
    """True when every content token in the claim appears in the cited pages."""
    claim_tokens = content_tokens(claim.text)
    if not claim_tokens:
        return False
    covered: set[str] = set()
    for evidence_id in claim.evidence_ids:
        covered |= content_tokens(approved[evidence_id].text)
    return claim_tokens <= covered


def validate_citations(
    result: GroundedGenerationResult,
    evidence: EvidencePackage,
    *,
    collection_id: UUID,
    allowed_version_ids: CollectionType[UUID] | None = None,
) -> tuple[PublicCitation, ...]:
    """Fail closed on unknown ids or claims the cited pages do not support. Do not repair."""
    approved = evidence.by_id
    if result.status is AnswerStatus.ANSWERED:
        if not result.claims:
            raise CitationValidationError("answered result has no claims")
        for claim in result.claims:
            if not claim.evidence_ids:
                raise CitationValidationError("answered claim has no evidence ids")
    referenced: list[str] = []
    for claim in result.claims:
        referenced.extend(claim.evidence_ids)
    unique: list[str] = []
    seen: set[str] = set()
    for evidence_id in referenced:
        if evidence_id in seen:
            continue
        seen.add(evidence_id)
        unique.append(evidence_id)
    citations: list[PublicCitation] = []
    for evidence_id in unique:
        record = approved.get(evidence_id)
        if record is None:
            metrics.incr("citation.validation_failed")
            raise CitationValidationError(f"unknown or unapproved evidence id {evidence_id}")
        if record.collection_id != collection_id:
            raise CitationValidationError("evidence does not belong to the requested collection")
        if (
            allowed_version_ids is not None
            and record.document_version_id not in allowed_version_ids
        ):
            raise CitationValidationError("evidence document version is not searchable")
        citations.append(
            PublicCitation(
                document_id=record.document_id,
                document_version_id=record.document_version_id,
                document_name=record.document_name,
                page_start=record.page_start,
                page_end=record.page_end,
            )
        )
    if result.status is AnswerStatus.ANSWERED:
        for claim in result.claims:
            if not _claim_supported(claim, approved):
                metrics.incr("citation.validation_failed")
                raise CitationValidationError("answered claim is not supported by cited evidence")
    if result.status is AnswerStatus.ANSWERED and not citations:
        raise CitationValidationError("answered result has no approved citations")
    logger.info(
        "citations validated count=%s status=%s",
        len(citations),
        result.status,
        extra={"correlation_id": get_correlation_id()},
    )
    return tuple(citations)
