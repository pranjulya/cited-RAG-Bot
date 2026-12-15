from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Sequence
from uuid import UUID

from cited_rag.application.retrieval.fusion import FusionStrategy
from cited_rag.application.retrieval.retrievers import (
    ChunkLoader,
    _candidates_from_hits,
    _search_dense,
    _search_sparse,
    chunk_lookup,
)
from cited_rag.domain.enums import RetrievalSource
from cited_rag.domain.exceptions import DenseRetrievalError, SparseRetrievalError
from cited_rag.domain.indexing import SearchHit
from cited_rag.domain.models.chunk import Chunk
from cited_rag.domain.models.evaluation import EvaluationRunConfig
from cited_rag.domain.models.retrieval import FusedCandidate
from cited_rag.observability.correlation import get_correlation_id
from cited_rag.ports.embedding import EmbeddingProvider
from cited_rag.ports.retrieval_store import RetrievalStore
from cited_rag.ports.sparse_encoder import SparseEncoder

logger = logging.getLogger("cited_rag.retrieval")


def _union_point_ids(*groups: Sequence[SearchHit]) -> list[UUID]:
    seen: set[UUID] = set()
    ordered: list[UUID] = []
    for hits in groups:
        for hit in hits:
            if hit.point_id in seen:
                continue
            seen.add(hit.point_id)
            ordered.append(hit.point_id)
    return ordered


async def retrieve_hybrid(
    query: str,
    *,
    embedder: EmbeddingProvider,
    encoder: SparseEncoder,
    store: RetrievalStore,
    chunks: Sequence[Chunk] = (),
    collection_id: UUID,
    document_version_ids: Sequence[UUID],
    top_k: int,
    fusion: FusionStrategy,
    fused_top_k: int,
    evaluation: EvaluationRunConfig | None = None,
    load_chunks: ChunkLoader | None = None,
) -> list[FusedCandidate]:
    """Run dense and sparse search independently, then hydrate chunks once.

    Production callers omit `evaluation` so both retrievers always run.
    Ablations use EvaluationRunConfig; that is not a production fallback.

    Chunk hydration uses the caller's database session. AsyncSession rejects
    concurrent operations, so the two searches must finish before any load.
    """
    started = time.perf_counter()
    run = evaluation if evaluation is not None else EvaluationRunConfig()
    if not run.include_dense and not run.include_sparse:
        raise ValueError("evaluation run must include dense or sparse retrieval")

    async def _dense_hits() -> list[SearchHit]:
        if not run.include_dense:
            return []
        return await _search_dense(
            query,
            embedder=embedder,
            store=store,
            collection_id=collection_id,
            document_version_ids=document_version_ids,
            top_k=top_k,
        )

    async def _sparse_hits() -> list[SearchHit]:
        if not run.include_sparse:
            return []
        return await _search_sparse(
            query,
            encoder=encoder,
            store=store,
            collection_id=collection_id,
            document_version_ids=document_version_ids,
            top_k=top_k,
        )

    dense_hits, sparse_hits = await asyncio.gather(_dense_hits(), _sparse_hits())
    loader = load_chunks if load_chunks is not None else chunk_lookup(chunks)
    point_ids = _union_point_ids(dense_hits, sparse_hits)
    loaded = await loader(point_ids) if point_ids else []
    dense = _candidates_from_hits(
        dense_hits,
        loaded,
        RetrievalSource.DENSE,
        collection_id=collection_id,
        document_version_ids=document_version_ids,
        error_cls=DenseRetrievalError,
    )
    sparse = _candidates_from_hits(
        sparse_hits,
        loaded,
        RetrievalSource.SPARSE,
        collection_id=collection_id,
        document_version_ids=document_version_ids,
        error_cls=SparseRetrievalError,
    )
    fused = fusion.fuse(dense, sparse, limit=fused_top_k)
    logger.info(
        "hybrid retrieval dense=%s sparse=%s fused=%s top_k=%s fused_top_k=%s latency_ms=%s",
        len(dense),
        len(sparse),
        len(fused),
        top_k,
        fused_top_k,
        int((time.perf_counter() - started) * 1000),
        extra={"correlation_id": get_correlation_id()},
    )
    return fused
