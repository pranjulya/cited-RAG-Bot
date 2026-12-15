from __future__ import annotations

import json
import math
from pathlib import Path
from uuid import uuid4

import pytest

from cited_rag.domain.models.decision import EvidenceDecision
from cited_rag.evaluation.dataset import load_golden_dataset
from cited_rag.evaluation.metrics import (
    false_answer_rate,
    mrr,
    ndcg_at_k,
    no_answer_precision,
    no_answer_recall,
    recall_at_k,
)


class _FakeDecisioner:
    async def decide(self, question: str, evidence: object) -> EvidenceDecision:
        del evidence
        return EvidenceDecision(
            answerable_probability=0.9 if "leave" in question else 0.1,
            model="fake-jev",
        )


def test_recall_mrr_ndcg_hand_calculated() -> None:
    a, b, c = uuid4(), uuid4(), uuid4()
    retrieved = [a, c, b]
    relevant = {a, b}
    assert recall_at_k(retrieved, relevant, 2) == 0.5
    assert mrr(retrieved, relevant) == 1.0
    dcg = 1.0 / math.log2(2) + 1.0 / math.log2(4)
    idcg = 1.0 / math.log2(2) + 1.0 / math.log2(3)
    assert ndcg_at_k(retrieved, relevant, 3) == dcg / idcg


def test_ndcg_uses_log2_ranks() -> None:
    a, b = uuid4(), uuid4()
    relevant = {a}
    assert ndcg_at_k([a, b], relevant, 2) == 1.0
    assert ndcg_at_k([b, a], relevant, 2) == (1.0 / math.log2(3))


def test_no_answer_metrics() -> None:
    assert no_answer_precision(abstained=2, abstained_correct=2) == 1.0
    assert no_answer_recall(unanswerable=2, abstained_correct=1) == 0.5
    assert false_answer_rate(unanswerable=2, answered_unanswerable=1) == 0.5


def test_empty_relevant_labels_are_not_perfect_scores() -> None:
    assert recall_at_k([], set(), 5) == 0.0
    assert ndcg_at_k([], set(), 5) == 0.0
    assert mrr([], set()) == 0.0


def _write_golden(path: Path, version: str, cases: list[dict[str, object]]) -> None:
    path.write_text(json.dumps({"version": version, "cases": cases}), encoding="utf-8")


@pytest.mark.asyncio
async def test_unlabeled_case_does_not_change_labeled_retrieval() -> None:
    """golden-v1 has one hit and one case with no relevant labels.

    Recall, nDCG, and MRR must describe the labeled hit only. The unlabeled
    case stays in the no-answer metrics.
    """
    from cited_rag.evaluation.run import run_evaluation

    manifest = await run_evaluation(Path("evaluation/golden/v1.json"))
    assert manifest.layers.cases == 2
    assert manifest.layers.recall_at_5 == 1.0
    assert manifest.layers.ndcg_at_5 == 1.0
    assert manifest.layers.mrr == 1.0
    assert manifest.layers.no_answer_recall == 1.0
    assert manifest.layers.false_answer_rate == 0.0
    assert manifest.layers.citation_validity == 1.0


@pytest.mark.asyncio
async def test_answerable_miss_is_not_rescued_by_an_unlabeled_case(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from cited_rag.evaluation.run import run_evaluation

    path = tmp_path / "golden.json"
    _write_golden(
        path,
        "miss-plus-unlabeled",
        [
            {
                "id": "answerable-miss",
                "question": "How much leave?",
                "answerable": True,
                "relevant_texts": ["Employees receive 20 days of leave."],
            },
            {
                "id": "unanswerable",
                "question": "Who leads OpenAI?",
                "answerable": False,
                "relevant_texts": [],
            },
        ],
    )

    async def _retrieve_nothing(*_args: object, **_kwargs: object) -> list[object]:
        return []

    monkeypatch.setattr("cited_rag.evaluation.run.retrieve_hybrid", _retrieve_nothing)
    manifest = await run_evaluation(path)
    assert manifest.layers.cases == 2
    assert manifest.layers.recall_at_5 == 0.0
    assert manifest.layers.ndcg_at_5 == 0.0
    assert manifest.layers.no_answer_recall == 1.0


@pytest.mark.asyncio
async def test_citation_validity_requires_relevant_text(tmp_path: Path) -> None:
    from cited_rag.evaluation.run import run_evaluation

    path = tmp_path / "golden.json"
    _write_golden(
        path,
        "wrong-citation",
        [
            {
                "id": "wrong-page",
                "question": "How much leave?",
                "answerable": True,
                "relevant_texts": ["Sabbatical requires director approval."],
            },
            {
                "id": "unanswerable",
                "question": "Who leads OpenAI?",
                "answerable": False,
                "relevant_texts": [],
            },
        ],
    )
    manifest = await run_evaluation(path)
    assert manifest.layers.cases == 2
    assert manifest.layers.citation_validity == 0.0
    assert manifest.layers.no_answer_recall == 1.0
    assert manifest.layers.false_answer_rate == 0.0


def test_matrix_dataset_flag_selects_that_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from cited_rag.evaluation.__main__ import main

    dataset = tmp_path / "one.json"
    _write_golden(
        dataset,
        "custom-one",
        [
            {
                "id": "only",
                "question": "How much leave?",
                "answerable": True,
                "relevant_texts": ["Employees receive 20 days of leave."],
            }
        ],
    )
    out = tmp_path / "matrix.json"
    monkeypatch.setattr(
        "sys.argv",
        [
            "cited_rag.evaluation",
            "--matrix",
            "--dataset",
            str(dataset),
            "--out",
            str(out),
        ],
    )
    main()
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert [row["name"] for row in payload] == [
        "dense-only",
        "sparse-only",
        "hybrid",
        "hybrid-rerank",
    ]
    assert all(row["cases"] == 1 for row in payload)


@pytest.mark.asyncio
async def test_evaluation_command_writes_layer_results(tmp_path: Path) -> None:
    from cited_rag.evaluation.run import persist_manifest, run_evaluation

    manifest = await run_evaluation(Path("evaluation/golden/v1.json"))
    out = tmp_path / "latest.json"
    persist_manifest(manifest, out)
    assert manifest.layers.cases == 2
    assert 0.0 <= manifest.layers.recall_at_5 <= 1.0
    assert out.is_file()
    assert "recall_at_5" in out.read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_evaluation_can_compare_opt_in_shadow_decisions() -> None:
    from cited_rag.evaluation.run import run_evaluation

    manifest = await run_evaluation(
        Path("evaluation/golden/v1.json"),
        decisioner=_FakeDecisioner(),
    )

    assert manifest.jev_shadow is not None
    assert manifest.jev_shadow.cases == 2
    assert manifest.jev_shadow.failures == 0
    assert manifest.jev_shadow.agreement == 1.0
    assert set(manifest.jev_shadow.probabilities) == {"leave-policy", "unsupported-secret"}


def test_evaluation_matrix_cli_writes_ablations(tmp_path: Path, monkeypatch) -> None:
    from cited_rag.evaluation.__main__ import main

    out = tmp_path / "matrix.json"
    monkeypatch.setattr(
        "sys.argv",
        ["cited_rag.evaluation", "--matrix", "--out", str(out)],
    )
    main()
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert [row["name"] for row in payload] == [
        "dense-only",
        "sparse-only",
        "hybrid",
        "hybrid-rerank",
    ]
    assert all("recall_at_5" in row and "mrr" in row for row in payload)


def test_golden_dataset_loads() -> None:
    dataset = load_golden_dataset(Path("evaluation/golden/v1.json"))
    assert dataset.version == "golden-v1"
    assert {case.id for case in dataset.cases} == {"leave-policy", "unsupported-secret"}
    leave = next(case for case in dataset.cases if case.id == "leave-policy")
    assert leave.answerable is True
    secret = next(case for case in dataset.cases if case.id == "unsupported-secret")
    assert secret.answerable is False


@pytest.mark.parametrize(
    ("payload", "error"),
    [
        ([], "must be an object"),
        ({"version": "", "cases": [{}]}, "version"),
        ({"version": "v1", "cases": []}, "nonempty array"),
        ({"version": "v1", "cases": [None]}, r"cases\[0\] must be an object"),
        (
            {"version": "v1", "cases": [{"id": "case", "question": "Q?", "answerable": "false"}]},
            r"cases\[0\].answerable must be a boolean",
        ),
        (
            {
                "version": "v1",
                "cases": [{"id": "case", "question": "Q?", "relevant_texts": "text"}],
            },
            r"cases\[0\].relevant_texts must be an array of nonblank strings",
        ),
        (
            {"version": "v1", "cases": [{"id": "case", "question": "Q?", "tags": [1]}]},
            r"cases\[0\].tags must be an array of nonblank strings",
        ),
        (
            {"version": "v1", "cases": [{"id": "case", "question": "   "}]},
            r"cases\[0\].question must be a nonblank string",
        ),
        (
            {"version": "v1", "cases": [{"id": "case", "question": "Q?"}] * 2},
            r"cases\[1\].id duplicates an earlier case",
        ),
    ],
)
def test_golden_dataset_rejects_malformed_input(
    tmp_path: Path, payload: object, error: str
) -> None:
    path = tmp_path / "golden.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match=error):
        load_golden_dataset(path)
