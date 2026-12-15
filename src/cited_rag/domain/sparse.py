from __future__ import annotations

import re
from dataclasses import dataclass

# lexical_tf_v1 tokens. No match means the sparse vector has no indices.
_LEXICAL_TOKEN = re.compile(r"[A-Za-z0-9_]+")

LEXICAL_ENCODER_NAME = "lexical_tf_v1"
LEXICAL_ENCODER_VERSION = "v1"
BM42_ENCODER_NAME = "fastembed-bm42"
BM42_MODEL = "Qdrant/bm42-all-minilm-l6-v2-attentions"


@dataclass(frozen=True, slots=True)
class SparseEncoderConfig:
    name: str = LEXICAL_ENCODER_NAME
    version: str = LEXICAL_ENCODER_VERSION

    def as_record(self) -> dict[str, str]:
        return {"name": self.name, "version": self.version}

    @classmethod
    def for_backend(cls, backend: str) -> SparseEncoderConfig:
        if backend == "lexical":
            return cls(name=LEXICAL_ENCODER_NAME, version=LEXICAL_ENCODER_VERSION)
        if backend == "bm42":
            return cls(name=BM42_ENCODER_NAME, version=BM42_MODEL)
        raise ValueError(f"unsupported sparse encoder backend: {backend}")


def lexical_tokens(text: str) -> list[str]:
    """Tokens kept by lexical_tf_v1. Empty when the text has no ASCII word."""
    return _LEXICAL_TOKEN.findall(text)
