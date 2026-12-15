from __future__ import annotations

import json

from cited_rag.domain.enums import AnswerStatus
from cited_rag.domain.lexical import content_tokens
from cited_rag.domain.models.generation import Claim, GenerationPrompt, GroundedGenerationResult


def _evidence_items(evidence_json: str) -> list[dict[str, str]]:
    payload = json.loads(evidence_json) if evidence_json else {"evidence": []}
    items = payload.get("evidence", []) if isinstance(payload, dict) else []
    parsed: list[dict[str, str]] = []
    for item in items:
        if isinstance(item, dict) and "id" in item and "text" in item:
            parsed.append({"id": str(item["id"]), "text": str(item["text"])})
    return parsed


class HeuristicGroundedGenerator:
    """Deterministic test/dev generator. Not an LLM."""

    name = "heuristic-v1"

    async def generate(self, prompt: GenerationPrompt) -> GroundedGenerationResult:
        query_tokens = content_tokens(prompt.question)
        scored: list[tuple[int, set[str], str, str]] = []
        for item in _evidence_items(prompt.evidence_json):
            overlap = query_tokens & content_tokens(item["text"])
            if overlap:
                scored.append((len(overlap), overlap, item["id"], item["text"]))
        best = max((score for score, _, _, _ in scored), default=0)
        # Tie the best overlap only. A half-of-best cutoff also cites a parking-map
        # page for a vacation-days question. One shared token is not support unless
        # it covers every content token in the question; otherwise "ceo" returns
        # the whole hostile chunk.
        relevant = [
            (item_id, text)
            for score, overlap, item_id, text in sorted(scored, key=lambda row: -row[0])
            if score == best and (score >= 2 or overlap == query_tokens)
        ]
        supporting = [item_id for item_id, _ in relevant]
        snippets = [text for _, text in relevant]
        if not supporting:
            return GroundedGenerationResult(
                status=AnswerStatus.INSUFFICIENT_EVIDENCE,
                answer=(
                    "The available documents do not provide enough evidence "
                    "to answer this question."
                ),
                claims=(),
                model=self.name,
                input_tokens=len(prompt.question.split()),
                output_tokens=12,
            )
        answer = " ".join(snippets)
        return GroundedGenerationResult(
            status=AnswerStatus.ANSWERED,
            answer=answer,
            claims=(Claim(text=answer, evidence_ids=tuple(supporting)),),
            model=self.name,
            input_tokens=len(prompt.question.split()),
            output_tokens=len(answer.split()),
        )
