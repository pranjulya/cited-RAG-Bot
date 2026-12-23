from __future__ import annotations

import json
import re

from cited_rag.domain.enums import AnswerStatus
from cited_rag.domain.models.generation import Claim, GenerationPrompt, GroundedGenerationResult

_TOKEN = re.compile(r"[A-Za-z0-9_]+")

# Function words carry no evidence. Without this list, "how many days do employees get"
# matches any chunk that says "employees" and the answer quotes unrelated text.
# "much", "many", "long" and "get" only shape the question ("how long", "do I get").
_STOPWORDS = frozenset(
    """
    a an and are as at be been but by can could did do does for from get had has have how
    i if in into is it its long many may me might more most much my no not of on or our
    should so than that the their them then there these they this to too was we were what
    when where which who whom why will with would you your
    """.split()
)


def _stem(token: str) -> str:
    """Fold the endings that split "remotely"/"remote" and "days"/"day". Not a full stemmer."""
    if token.endswith("ly") and len(token) >= 6:
        return token[:-2]
    if token.endswith("ies") and len(token) >= 5:
        return token[:-3] + "y"
    if token.endswith("s") and not token.endswith("ss") and len(token) >= 4:
        return token[:-1]
    return token


def _content_tokens(text: str) -> set[str]:
    words = (token.lower() for token in _TOKEN.findall(text))
    return {_stem(word) for word in words if word not in _STOPWORDS}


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
        query_tokens = _content_tokens(prompt.question)
        # Every content word of the question must appear in the quoted item. Partial overlap
        # is not support: "sick leave" shares "leave" with the annual-leave page, and the
        # word this rule finds missing ("sick") is the one the question is about.
        relevant = [
            (item["id"], item["text"])
            for item in _evidence_items(prompt.evidence_json)
            if query_tokens and query_tokens <= _content_tokens(item["text"])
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
