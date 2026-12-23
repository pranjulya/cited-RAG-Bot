"""Regression: the default generator must not answer questions the sample PDF does not cover.

It used to answer whenever one content word overlapped, so "Who is the CEO of Acme?"
returned the remote-work page and a sick-leave question returned annual leave. The
texts below are the pages of samples/acme-hr-policy.pdf.
"""

from __future__ import annotations

import pytest
from tests.unit.test_generation import _package

from cited_rag.adapters.generation.heuristic import HeuristicGroundedGenerator
from cited_rag.application.generation import generate_grounded_answer
from cited_rag.domain.enums import AnswerStatus

PAGES = (
    "Acme Corp - Employee Handbook - Section 1: Annual Leave\n"
    "Full-time employees receive 24 days of paid annual leave per calendar year.\n"
    "Leave accrues monthly at two days per month of service.\n"
    "Up to five unused days may be carried into the next calendar year.",
    "Section 2: Remote Work\n"
    "Remote work is allowed up to three days per week with manager approval.\n"
    "Employees must be reachable during core hours from 10:00 to 16:00.\n"
    "Acme provides a one-time home office allowance of 500 USD.",
    "Section 3: Expenses\n"
    "Expense claims must be submitted within 30 days with original receipts.\n"
    "Meals during business travel are reimbursed up to 60 USD per day.\n"
    "Economy class is required for flights shorter than six hours.",
    "Section 4: Parental Leave\n"
    "Primary caregivers receive 16 weeks of fully paid parental leave.\n"
    "Secondary caregivers receive 4 weeks of fully paid parental leave.\n"
    "Parental leave must start within 12 months of the birth or adoption.",
)


async def _ask(question: str):  # type: ignore[no-untyped-def]
    return await generate_grounded_answer(
        question,
        _package(*PAGES),
        generator=HeuristicGroundedGenerator(),
        timeout_seconds=1,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("question", "evidence_id"),
    [
        ("How many days of paid annual leave do employees get?", "E1"),
        ("Can I work remotely?", "E2"),
        ("How long is parental leave for primary caregivers?", "E4"),
    ],
)
async def test_documented_questions_cite_one_page(question: str, evidence_id: str) -> None:
    result = await _ask(question)
    assert result.status is AnswerStatus.ANSWERED
    assert result.claims[0].evidence_ids == (evidence_id,)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "question",
    [
        "What is the dress code?",
        "Who is the CEO of Acme?",
        "How many days of sick leave do employees get?",
        "How many employees get a company car?",
    ],
)
async def test_uncovered_questions_abstain(question: str) -> None:
    result = await _ask(question)
    assert result.status is AnswerStatus.INSUFFICIENT_EVIDENCE
    assert result.claims == ()
