<!-- agent-context-pack:v1 -->
# AGENTS.md

Entry point for AI agents and contributors. Read this first; open other files only when a branch below applies.

## Identity

- **Project:** cited-RAG-Bot
- FastAPI RAG service and web console for PDF question answering with page-level evidence citations.
- Source roots: `src/`, `web/src/`, `scripts/`.
- Tests and committed evidence are the behavioral contract; planned paths are not treated as implemented.

## Working Rule

Treat `docs/architecture.md` as the current map. Open source only for the specific change; use the module map before broader discovery.

## Read by Branch

| Branch | Read |
|---|---|
| Any implementation or status change | `docs/agent-rules.md` first |
| Changing a flow, state model, or invariant | `docs/architecture.md` |
| New capability or changed requirement | `docs/requirements.md` and its change protocol |
| Why a constraint exists | `docs/decisions.md` |

## Module Map

| Path | Owns |
|---|---|
| `src/cited_rag/adapters/chunking/page_window.py`, `src/cited_rag/adapters/decision/typesafe.py`, `src/cited_rag/adapters/embedding/hashing.py`, `src/cited_rag/adapters/generation/heuristic.py` | related source areas responsibilities: page-window, typesafe, hashing |
| `src/cited_rag/adapters/generation/openai_compatible.py`, `src/cited_rag/adapters/parser/docling.py`, `src/cited_rag/adapters/parser/preflight.py`, `src/cited_rag/adapters/parser/pypdf.py` | related source areas responsibilities: openai-compatible, docling, preflight |
| `src/cited_rag/adapters/persistence/postgres/base.py`, `src/cited_rag/adapters/persistence/postgres/errors.py`, `src/cited_rag/adapters/persistence/postgres/mapping.py`, `src/cited_rag/adapters/persistence/postgres/models.py` | src/cited_rag/adapters/persistence/postgres responsibilities: base, errors, mapping |
| `src/cited_rag/adapters/persistence/postgres/repositories.py`, `src/cited_rag/adapters/persistence/postgres/session.py`, `src/cited_rag/adapters/persistence/postgres/uow.py`, `src/cited_rag/adapters/queue/arq_redis.py` | related source areas responsibilities: repositories, session, uow |
| `src/cited_rag/adapters/queue/memory.py`, `src/cited_rag/adapters/rerank/overlap.py`, `src/cited_rag/adapters/retrieval/memory.py`, `src/cited_rag/adapters/retrieval/qdrant.py` | related source areas responsibilities: memory, overlap, memory |
| `src/cited_rag/adapters/sparse/fastembed_bm42.py`, `src/cited_rag/adapters/sparse/lexical.py`, `src/cited_rag/adapters/storage/local.py`, `src/cited_rag/api/deps.py` | related source areas responsibilities: fastembed-bm42, lexical, local |
| `src/cited_rag/api/health.py`, `src/cited_rag/api/routes/collections.py`, `src/cited_rag/api/routes/documents.py`, `src/cited_rag/api/routes/query.py` | related source areas responsibilities: health, collections, documents |
| `src/cited_rag/application/chunking.py`, `src/cited_rag/application/citations.py`, `src/cited_rag/application/context.py`, `src/cited_rag/application/deletion.py` | src/cited_rag/application responsibilities: chunking, citations, context |
| `src/cited_rag/application/generation.py`, `src/cited_rag/application/indexing.py`, `src/cited_rag/application/ingestion.py`, `src/cited_rag/application/no_answer.py` | src/cited_rag/application responsibilities: generation, indexing, ingestion |
| `src/cited_rag/application/parsing.py`, `src/cited_rag/application/prompt.py`, `src/cited_rag/application/query.py`, `src/cited_rag/application/rerank.py` | src/cited_rag/application responsibilities: parsing, prompt, query |
| `src/cited_rag/application/retrieval/fusion.py`, `src/cited_rag/application/retrieval/hybrid.py`, `src/cited_rag/application/retrieval/retrievers.py`, `src/cited_rag/application/upload.py` | related source areas responsibilities: fusion, hybrid, retrievers |
| `src/cited_rag/config.py`, `src/cited_rag/domain/chunking.py`, `src/cited_rag/domain/clock.py`, `src/cited_rag/domain/embedding.py` | related source areas responsibilities: config, chunking, clock |
| `src/cited_rag/domain/enums.py`, `src/cited_rag/domain/exceptions.py`, `src/cited_rag/domain/ids.py`, `src/cited_rag/domain/indexing.py` | src/cited_rag/domain responsibilities: enums, exceptions, ids |
| `src/cited_rag/domain/models/chunk.py`, `src/cited_rag/domain/models/citation.py`, `src/cited_rag/domain/models/collection.py`, `src/cited_rag/domain/models/decision.py` | src/cited_rag/domain/models responsibilities: chunk, citation, collection |
| `src/cited_rag/domain/models/document.py`, `src/cited_rag/domain/models/evaluation.py`, `src/cited_rag/domain/models/evidence.py`, `src/cited_rag/domain/models/generation.py` | src/cited_rag/domain/models responsibilities: document, evaluation, evidence |
| `src/cited_rag/domain/models/ingestion.py`, `src/cited_rag/domain/models/page.py`, `src/cited_rag/domain/models/policy.py`, `src/cited_rag/domain/models/principal.py` | src/cited_rag/domain/models responsibilities: ingestion, page, policy |
| `src/cited_rag/domain/models/query.py`, `src/cited_rag/domain/models/query_result.py`, `src/cited_rag/domain/models/retrieval.py`, `src/cited_rag/domain/parser.py` | related source areas responsibilities: query, query-result, retrieval |
| `src/cited_rag/domain/pdf.py`, `src/cited_rag/domain/policies.py`, `src/cited_rag/domain/sparse.py`, `src/cited_rag/evaluation/__main__.py` | related source areas responsibilities: pdf, policies, sparse |
| `src/cited_rag/evaluation/dataset.py`, `src/cited_rag/evaluation/experiments.py`, `src/cited_rag/evaluation/metrics.py`, `src/cited_rag/evaluation/run.py` | src/cited_rag/evaluation responsibilities: dataset, experiments, metrics |
| `src/cited_rag/main.py`, `src/cited_rag/observability/correlation.py`, `src/cited_rag/observability/metrics.py`, `src/cited_rag/observability/redact.py` | related source areas responsibilities: main, correlation, metrics |
| `src/cited_rag/observability/stages.py`, `src/cited_rag/observability/tracing.py`, `src/cited_rag/ports/chunker.py`, `src/cited_rag/ports/decision.py` | related source areas responsibilities: stages, tracing, chunker |
| `src/cited_rag/ports/embedding.py`, `src/cited_rag/ports/generation.py`, `src/cited_rag/ports/object_storage.py`, `src/cited_rag/ports/parser.py` | src/cited_rag/ports responsibilities: embedding, generation, object-storage |
| `src/cited_rag/ports/queue.py`, `src/cited_rag/ports/repositories.py`, `src/cited_rag/ports/reranker.py`, `src/cited_rag/ports/retrieval_store.py` | src/cited_rag/ports responsibilities: queue, repositories, reranker |
| `src/cited_rag/ports/sparse_encoder.py`, `src/cited_rag/workers/ingestion_worker.py`, `web/src/App.test.tsx`, `web/src/App.tsx` | related source areas responsibilities: sparse-encoder, ingestion-worker, App.test |
| `web/src/api.ts`, `web/src/auth.ts`, `web/src/main.tsx`, `web/src/test-setup.ts` | web/src responsibilities: api, auth, main |
| `web/src/vite-env.d.ts` | web/src responsibilities: vite-env.d |
| `scripts/check_docs.py` | Context-pack drift check used by `make docs-check` and CI |

## Conventions (Non-Obvious Only)

- Write the failing behavior check before non-trivial implementation.
- Preserve project status gates and evidence rules in `docs/agent-rules.md`.
- Keep dependencies minimal; record hard-to-reverse additions in `docs/decisions.md`.
- Update code and its affected context docs together.

## Verify Ladder

```bash
uv run pytest tests/ -q
make docs-check
```
