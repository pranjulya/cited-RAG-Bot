from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from cited_rag.adapters.embedding.hashing import HashEmbeddingProvider
from cited_rag.adapters.generation.heuristic import HeuristicGroundedGenerator
from cited_rag.adapters.rerank.overlap import LexicalOverlapReranker
from cited_rag.adapters.retrieval.memory import MemoryRetrievalStore
from cited_rag.adapters.sparse.lexical import LexicalSparseEncoder
from cited_rag.application.indexing import persist_dense_index, persist_sparse_index
from cited_rag.application.query import answer_question
from cited_rag.config import Settings
from cited_rag.domain.embedding import EmbeddingConfig
from cited_rag.domain.enums import AnswerStatus
from cited_rag.domain.models.chunk import Chunk
from cited_rag.domain.models.document import DocumentVersion


def _version() -> DocumentVersion:
    return DocumentVersion(
        document_id=uuid4(),
        collection_id=uuid4(),
        version_number=1,
        content_hash="h",
        original_filename="handbook.pdf",
        mime_type="application/pdf",
        size_bytes=10,
        storage_uri="local://a.pdf",
    )


def _chunk(version: DocumentVersion, order: int, text_value: str) -> Chunk:
    return Chunk(
        collection_id=version.collection_id,
        document_id=version.document_id,
        document_version_id=version.id,
        page_start=1,
        page_end=1,
        chunk_order=order,
        text=text_value,
        content_hash=f"h{order}",
    )


async def _index(
    version: DocumentVersion, chunks: list[Chunk], store: MemoryRetrievalStore
) -> None:
    config = EmbeddingConfig(dimension=8, batch_size=8, index_version="idx-1")
    await persist_dense_index(
        chunks,
        embedder=HashEmbeddingProvider(dimension=8),
        store=store,
        config=config,
    )
    await persist_sparse_index(
        chunks,
        encoder=LexicalSparseEncoder(),
        store=store,
        config=config,
    )


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        embedding_dimension=8,
        retrieval_top_k=5,
        fused_top_k=5,
        rerank_top_n=5,
        max_evidence_items=8,
        context_token_budget=500,
    )


@pytest.mark.asyncio
async def test_hybrid_query_loads_chunks_once_on_one_session() -> None:
    """Dense and sparse search share the request session.

    AsyncSession rejects overlapping operations, so hydration has to happen
    once, after both vector searches finish.
    """
    version = _version()
    chunks = [_chunk(version, 0, "Employees receive 20 days of leave.")]
    store = MemoryRetrievalStore()
    await _index(version, chunks, store)
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    calls = 0
    inflight = 0
    max_inflight = 0
    try:
        async with AsyncSession(engine) as session:

            async def load_chunks(chunk_ids: Sequence[UUID]) -> list[Chunk]:
                nonlocal calls, inflight, max_inflight
                calls += 1
                inflight += 1
                max_inflight = max(max_inflight, inflight)
                try:
                    await session.execute(text("select 1"))
                finally:
                    inflight -= 1
                wanted = set(chunk_ids)
                return [chunk for chunk in chunks if chunk.id in wanted]

            outcome = await answer_question(
                "How much leave?",
                collection_id=version.collection_id,
                document_version_ids=[version.id],
                document_names={version.document_id: "handbook.pdf"},
                load_chunks=load_chunks,
                embedder=HashEmbeddingProvider(dimension=8),
                encoder=LexicalSparseEncoder(),
                store=store,
                reranker=LexicalOverlapReranker(),
                generator=HeuristicGroundedGenerator(),
                settings=_settings(),
            )
    finally:
        await engine.dispose()

    assert calls == 1
    assert max_inflight == 1
    assert outcome.status is AnswerStatus.ANSWERED
    assert "20 days" in outcome.answer
    assert len(outcome.citations) == 1
    assert outcome.citations[0].page_start == 1
