from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class GoldenCase:
    id: str
    question: str
    answerable: bool
    relevant_texts: tuple[str, ...]
    tags: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class GoldenDataset:
    version: str
    cases: tuple[GoldenCase, ...]


def load_golden_dataset(path: Path) -> GoldenDataset:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("golden dataset must be an object")
    version = _nonblank_string(payload.get("version"), "version")
    raw_cases = payload.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise ValueError("cases must be a nonempty array")

    cases: list[GoldenCase] = []
    seen_ids: set[str] = set()
    for index, raw in enumerate(raw_cases):
        field = f"cases[{index}]"
        if not isinstance(raw, dict):
            raise ValueError(f"{field} must be an object")
        case_id = _nonblank_string(raw.get("id"), f"{field}.id")
        if case_id in seen_ids:
            raise ValueError(f"{field}.id duplicates an earlier case")
        question = _nonblank_string(raw.get("question"), f"{field}.question")
        answerable = raw.get("answerable", True)
        if not isinstance(answerable, bool):
            raise ValueError(f"{field}.answerable must be a boolean")
        cases.append(
            GoldenCase(
                id=case_id,
                question=question,
                answerable=answerable,
                relevant_texts=_string_array(
                    raw.get("relevant_texts", []), f"{field}.relevant_texts"
                ),
                tags=_string_array(raw.get("tags", []), f"{field}.tags"),
            )
        )
        seen_ids.add(case_id)
    return GoldenDataset(version=version, cases=tuple(cases))


def _nonblank_string(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a nonblank string")
    return value


def _string_array(value: object, field: str) -> tuple[str, ...]:
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise ValueError(f"{field} must be an array of nonblank strings")
    return tuple(value)
