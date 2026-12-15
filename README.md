# Cited RAG Bot

Ask a question about your PDFs and get an answer that names the page, or a clear refusal when the pages do not support one.

This is a teaching service: a FastAPI app, a Postgres record of every page and chunk, a Redis worker, and Qdrant for search. The web console in `web/` lets you watch that pipeline. The default setup needs no paid model key.

## What you will learn

- How a PDF becomes pages and chunks that still know their page number.
- How one chunk is stored twice, as a keyword vector and a dense vector, then merged with reciprocal rank fusion.
- How the app builds an evidence list (`E1`, `E2`, …), asks a generator to use only those ids, and rejects an id it did not hand out.
- How upload returns immediately with `QUEUED`, and a separate worker does the slow parse and index work.
- How a two-question fixture is scored, and what those scores leave out.
- How a small React console and an end-user chat call the same API.

Phase notes live in [`implementation/`](implementation/README.md) and [`Learning/`](Learning/README.md). Interview prompts are in [`Learning/interview-qa.md`](Learning/interview-qa.md).

## Requirements

| Need | What to install | Notes |
|---|---|---|
| Python 3.12 or newer | `python3` on your `PATH` | Create the virtualenv with `python3 -m venv .venv`. A binary named `python3.12` is often missing; `python3 --version` may print 3.13, which is fine. The package requires `>=3.12`. CI installs 3.12. |
| Docker | Docker Engine and the Compose plugin | Required for Postgres, Redis, and Qdrant, and for the API, worker, and console containers. This repo has no SQLite mode and no in-process Qdrant switch. |
| Postgres 16, Redis 7, Qdrant 1.13 | Started by Compose | Images: `postgres:16`, `redis:7`, `qdrant/qdrant:v1.13.6`. Compose publishes Postgres on **host port 5433**. |
| Node.js 22 or newer | For `web/` only | CI and `web/Dockerfile` use Node 22. `npm test` and `npm run build` also run on Node 24. Browser tests on Node 24 need the workaround in [Tests](#tests). |

Unit tests, `ruff`, `mypy`, the evaluation command, and the web unit tests and production build do **not** need Docker. The HTTP demo does.

The checked-in demo password is `replace-me`, and Compose publishes Postgres, Redis, and Qdrant on the host. Run that stack on your own machine.

## Quickstart

### 1. Python environment

```bash
python3 --version   # must be 3.12 or newer
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

Leave `.env` uncommitted. The copy already selects the free local stack: `pypdf`, hash embeddings, the lexical sparse encoder, the overlap reranker, and `CITED_RAG_GENERATION_BACKEND=heuristic`.

### 2. See an answer with no API key and no Docker

```bash
python -m cited_rag.evaluation
python -m cited_rag.evaluation --matrix
```

Those commands score the two-case file `evaluation/golden/v1.json` in memory. They do not upload `samples/acme-hr-policy.pdf` and they do not start the API. The first command writes `evaluation/results/latest.json`. `--matrix` writes `evaluation/results/matrix.json` and always loads `evaluation/golden/v1.json` (`--dataset` is ignored when `--matrix` is set).

`samples/acme-hr-policy.pdf` is a four-page text handbook (annual leave, remote work, expenses, parental leave). Rebuild it with `python scripts/make_demo_pdf.py`. There is no checked-in command that prints the handbook table below. The same default pieces the API uses (pypdf, one chunk per page on this short file, 32-dimensional hash embeddings, lexical sparse vectors, overlap rerank, heuristic generator) answer it like this:

| Question | Result |
|---|---|
| How many days of paid annual leave do employees get? | `ANSWERED`, page 1 (24 days of paid annual leave) |
| Can I work remotely? | `ANSWERED`, page 2 (up to three days a week, with approval) |
| How long is parental leave for primary caregivers? | `ANSWERED`, page 4 (16 weeks) |
| What is the dress code? | `INSUFFICIENT_EVIDENCE`, reason `MODEL_ABSTENTION`, no citations |
| What is the daily meal limit when travelling? | `INSUFFICIENT_EVIDENCE`, reason `MODEL_ABSTENTION`, no citations |

On this file each page is one chunk, so an `ANSWERED` result quotes that whole page. The meal paraphrase abstains even though page 3 says meals are reimbursed up to 60 USD per day, because the heuristic needs overlapping words. A hosted model is optional and is described under [Configuration](#configuration).

### 3. Full demo (needs Docker)

```bash
docker compose up --build -d --wait
```

Compose starts Postgres, Redis, Qdrant, a one-shot Alembic migrate, the API on port **8000**, the ingestion worker, and the console on port **8080**. The browser calls `http://localhost:8000` (the `VITE_API_BASE_URL` baked into the web image), which is the published API port on your machine.

To run the API, worker, and console from source, with Docker only for the three data services:

```bash
docker compose up -d --wait postgres redis qdrant
alembic upgrade head
```

Then three terminals, with the virtualenv active for the first two:

```bash
uvicorn cited_rag.main:app --reload --host 127.0.0.1 --port 8000
```

```bash
arq cited_rag.workers.ingestion_worker.WorkerSettings
```

```bash
cd web && npm ci && npm run dev -- --port 8080
```

`alembic upgrade head` reads `CITED_RAG_DATABASE_URL` from the environment, then from `.env`. The app does not migrate itself on startup. The API also reads `.env`. The worker's Redis address is the process environment only, falling back to `redis://localhost:6379/0`, which matches an unmodified `.env`. If you change the Redis URL, export `CITED_RAG_REDIS_URL` in the shell that starts `arq`.

Open [http://127.0.0.1:8080](http://127.0.0.1:8080) and enter `replace-me`. `/health` and `/ready` are open. Every `/v1/*` route requires `Authorization: Bearer replace-me`.

`docker compose` does not load `.env` into the containers. The API key, database URL, and generator inside Compose are the literals in `docker-compose.yml` (heuristic generator, key `replace-me`). Editing `.env` changes the host `uvicorn` process. It leaves the Compose API on the heuristic generator.

## Chat and console

The API key is kept in `sessionStorage` for the browser tab.

### End-user chat

Open [http://127.0.0.1:8080/chat](http://127.0.0.1:8080/chat).

1. Enter `replace-me`.
2. Create a knowledge base, for example `HR policies`.
3. Choose **Add PDF** and select `samples/acme-hr-policy.pdf`. Wait until the row says **Ready**.
4. Ask `How many days of paid annual leave do employees get?`
5. On an `ANSWERED` response, the source button is `[1] acme-hr-policy.pdf · page 1`. Open it for the quoted passage and the PDF page.
6. Ask `What is the dress code?` When the API returns `MODEL_ABSTENTION`, the chat says "Your documents don't contain a clear answer to this."

Each question is sent alone. Earlier messages are not included, and the conversation is not saved. Design notes: [`docs/architecture/decisions/ADR-014-end-user-chat.md`](docs/architecture/decisions/ADR-014-end-user-chat.md).

![Chat with a cited source open](docs/screenshots/ui-09-chat-desktop.png)

On this revision, step 4 does not reach that cited answer through HTTP. Dense search and sparse search both load chunk rows on the request's one database session. SQLAlchemy rejects the overlap, and the API returns **HTTP 503** with detail `sparse_retrieval_error` or `dense_retrieval_error`. The chat shows "The answer service is temporarily unavailable." Upload and the Ready label can still succeed. A collection with no Ready document returns HTTP 200, `INSUFFICIENT_EVIDENCE`, reason `NO_READY_DOCUMENTS`, because that path returns before search. The page table above is the in-process pipeline, which passes chunks in memory.

A phone-width capture is [`docs/screenshots/ui-09-chat-phone.png`](docs/screenshots/ui-09-chat-phone.png).

### Glass-box console

Open [http://127.0.0.1:8080](http://127.0.0.1:8080), enter `replace-me`, and choose **Connect**. The header shows health, readiness, and the generator (`heuristic` until you switch it).

1. Create a collection such as `Acme HR` and open it.
2. Upload `samples/acme-hr-policy.pdf`. The status column moves `QUEUED` → `PROCESSING` → `READY` while the worker runs. `FAILED` includes a `failure_code` (a scanned PDF is `PDF_UNSUPPORTED`).
3. Ask a question. The same 503 as the chat appears here as "Query service unavailable" plus the failure code. When a query returns 200, the page shows the answer or `Insufficient evidence` with the reason code, then the trace stages and evidence text.
4. Delete the document. The API returns `DELETING`. With no Ready version left, the next question is `NO_READY_DOCUMENTS`.

The narrow console capture is [`docs/screenshots/ui-08-ask-narrow.png`](docs/screenshots/ui-08-ask-narrow.png). Product notes: [`docs/product/glass-box-console.md`](docs/product/glass-box-console.md).

## Pipeline

```text
PDF
  → API checks the bytes and stores the file
  → Postgres row is QUEUED, and a Redis job is enqueued
  → worker: parse pages → chunk inside each page → hash embed + lexical sparse
  → both vectors stored in Qdrant on the chunk id
  → version becomes READY

question
  → dense search and sparse search
  → reciprocal rank fusion in the API process
  → overlap rerank
  → evidence package E1..En
  → generator (heuristic unless you opt into a hosted model)
  → citation check (every evidence id must be one the app supplied)
  → ANSWERED with page citations, or INSUFFICIENT_EVIDENCE
```

```mermaid
flowchart LR
  PDF[PDF upload] --> API[API]
  API --> PG[(Postgres)]
  API --> Redis[(Redis)]
  Redis --> Worker[Ingestion worker]
  Worker --> PG
  Worker --> QD[(Qdrant)]
  Q[Question] --> Dense[Dense search]
  Q --> Sparse[Sparse search]
  Dense --> RRF[RRF]
  Sparse --> RRF
  RRF --> Rerank[Overlap rerank]
  Rerank --> Gen[Generator]
  Gen --> Cite[Citation check]
  Cite --> Out[Answer or abstain]
```

Fusion stays in the API process. A timeout or a store error fails the request (`dense_retrieval_error`, `sparse_retrieval_error`, `hybrid_fusion_error`, `reranker_error`, `generation_provider_error`) instead of answering from a partial path. Empty hit lists still fuse. Hash embeddings, the overlap reranker, and the heuristic generator are the local defaults. The shipped query settings are `CITED_RAG_RRF_K=60` and `CITED_RAG_RERANK_TOP_N=10`.

Diagrams with more detail: [`docs/architecture/diagrams/`](docs/architecture/diagrams/README.md).

## Measured retrieval (golden-v1)

Two cases in `evaluation/golden/v1.json`: one answerable leave sentence, and one unanswerable question with an empty relevant list. Reproduce with `python -m cited_rag.evaluation --matrix`.

| Config | Recall@5 | MRR | nDCG@5 | Citation validity | No-answer P / R | False-answer |
|---|---:|---:|---:|---:|---:|---:|
| dense-only | 1.000 | 0.250 | 0.815 | 1.000 | 1.000 / 1.000 | 0.000 |
| sparse-only | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 / 1.000 | 0.000 |
| hybrid | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 / 1.000 | 0.000 |
| hybrid-rerank | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 / 1.000 | 0.000 |

Latency prints as `0` ms. Dense-only still finds the answerable sentence and ranks it worse (MRR 0.250). The other three configs tie because that sentence is a lexical hit. On this revision, recall and nDCG treat an empty relevant list as 1.0, and MRR treats it as 0.0, so the unanswerable case pulls recall and nDCG up and MRR down. Citation validity means the citation check did not raise, including abstentions that have no claims. The same numbers, with the harness write-up, are in [`reports/v1-defaults.md`](reports/v1-defaults.md).

## API

Interactive schema: `GET /docs` (and `/openapi.json`) while the API is running. Send `Authorization: Bearer replace-me` on every `/v1/*` call. A missing or wrong key is HTTP 401 `{"detail":"unauthorized"}`. Responses echo `X-Correlation-ID` when you send one, or a generated id.

```bash
export AUTH='Authorization: Bearer replace-me'
curl -sS http://127.0.0.1:8000/health
curl -sS http://127.0.0.1:8000/ready
curl -sS -X POST http://127.0.0.1:8000/v1/collections \
  -H "$AUTH" -H 'Content-Type: application/json' \
  -d '{"name":"HR policies"}'
```

`GET /health` is `{"status":"ok"}` when the process is up. It does not check Postgres, Redis, or Qdrant.

`GET /ready` is `{"status":"ok"}` when Postgres answers `SELECT 1` and the storage directory is writable. When `CITED_RAG_QDRANT_URL` is set, it also requests `{url}/readyz`. When `CITED_RAG_REDIS_URL` is set, it also `PING`s Redis. A failure is HTTP 503:

```json
{"detail":{"status":"not_ready","reason":"redis"}}
```

`reason` is `database`, `storage`, `qdrant`, or `redis`.

Create collection returns HTTP 201:

```json
{"collection_id":"<uuid>","name":"HR policies","status":"ACTIVE"}
```

Upload uses the multipart field name `file` and returns HTTP 202:

```bash
curl -sS -X POST "http://127.0.0.1:8000/v1/collections/<collection_id>/documents" \
  -H "$AUTH" \
  -F "file=@samples/acme-hr-policy.pdf"
```

```json
{"document_id":"<uuid>","document_version_id":"<uuid>","status":"QUEUED"}
```

Poll `GET /v1/documents/<document_id>` until `status` is `READY`. Public statuses are `QUEUED`, `PROCESSING`, `READY`, `FAILED`, `DELETING`, and `DELETED`. An internal `UPLOADED` row is shown as `QUEUED`. A `FAILED` row includes `failure_code` and `failure_message`. Uploading the same bytes again returns the existing row. While that row is `QUEUED`, the second upload does not enqueue another job.

```bash
curl -sS -X POST "http://127.0.0.1:8000/v1/collections/<collection_id>/query" \
  -H "$AUTH" -H 'Content-Type: application/json' \
  -d '{"question":"How many days of paid annual leave do employees get?"}'
```

On this revision that call returns HTTP 503 `{"detail":"sparse_retrieval_error"}` or `{"detail":"dense_retrieval_error"}` once the document is `READY` and both searches have hits. A collection that has no Ready version returns HTTP 200:

```json
{
  "request_id": "<uuid>",
  "status": "INSUFFICIENT_EVIDENCE",
  "answer": "The available documents do not provide enough evidence to answer this question.",
  "citations": [],
  "reason": "NO_READY_DOCUMENTS",
  "generation_backend": "heuristic",
  "trace": {
    "correlation_id": "<id>",
    "stages": [
      {"name": "query.request", "duration_ms": 0, "status": "ok"},
      {"name": "query.fusion", "duration_ms": 0, "status": "skipped"},
      {"name": "query.rerank", "duration_ms": 0, "status": "skipped"},
      {"name": "query.context_build", "duration_ms": 0, "status": "skipped"},
      {"name": "query.generation", "duration_ms": 0, "status": "skipped"},
      {"name": "query.citation_validate", "duration_ms": 0, "status": "skipped"}
    ],
    "evidence": []
  }
}
```

Stage `duration_ms` values vary. The stage names, and `skipped` after `query.request`, are what an empty collection returns. When a query does finish as `ANSWERED`, each citation is `{document_id, document_version_id, document_name, page_start, page_end}` with no chunk id. `reason` is null. Trace evidence items are `{id, document_id, document_version_id, document_name, page_start, page_end, text, truncated}` and `id` is `E1`, `E2`, and so on. Other abstain reasons are `NO_RETRIEVAL_RESULTS`, `WEAK_EVIDENCE`, `CONTEXT_EMPTY`, and `MODEL_ABSTENTION`.

| Method and path | Success | Notes |
|---|---|---|
| `GET /health` | 200 `{"status":"ok"}` | No auth |
| `GET /ready` | 200 or 503 | No auth. See the `reason` values above |
| `GET /v1/collections` | 200 list | Owned collections only |
| `POST /v1/collections` | 201 | Body `{"name":"..."}` (1–255 characters) |
| `GET /v1/collections/{id}` | 200 or 404 `collection_not_found` | |
| `GET /v1/collections/{id}/documents` | 200 list | |
| `POST /v1/collections/{id}/documents` | 202 `QUEUED` | Multipart field `file` |
| `POST /v1/collections/{id}/documents/{document_id}/versions` | 202 | A new PDF for an existing document |
| `GET /v1/documents/{id}` | 200 | Includes `failure_code` when `FAILED` |
| `GET /v1/documents/{id}/content` | 200 `application/pdf` | The original bytes. `Cache-Control: private, no-store` |
| `DELETE /v1/documents/{id}` | 202 `{"document_id","status":"DELETING"}` | Worker then purges storage and index rows |
| `POST /v1/collections/{id}/query` | 200 or 503 | Body `{"question":"..."}` |

Common error bodies are `{"detail":"<code>"}`:

| HTTP | `detail` | When |
|---|---|---|
| 400 | `empty_question`, `empty_file`, `invalid_pdf` | Blank question, empty upload, or bytes that are not a PDF |
| 401 | `unauthorized` | Missing or wrong bearer token |
| 404 | `collection_not_found`, `document_not_found` | Unknown id, or a document owned by someone else |
| 413 | `too_large`, `query_too_long` | Upload over `CITED_RAG_MAX_UPLOAD_BYTES` (20 MiB), or a question longer than `CITED_RAG_QUERY_MAX_CHARS` (4000) |
| 422 | `citation_validation_failed` | The generator cited an evidence id the app did not supply |
| 503 | `queue_unavailable`, `storage_unavailable`, `database_not_configured`, `query_dependencies_unavailable`, `sparse_retrieval_error`, `dense_retrieval_error`, `hybrid_fusion_error`, `reranker_error`, `generation_provider_error` | A dependency failed. The query codes are the lowercase failure names |

One API key is one tenant. Every successful call is the same owner, so anyone who has `replace-me` can see every collection on that process.

## Configuration

Settings use the prefix `CITED_RAG_`. The API and Alembic read process environment first, then `.env`. Unknown `CITED_RAG_*` names are rejected. Empty values are ignored. Copy [`.env.example`](.env.example) to `.env`.

| Variable | Default | `.env.example` | Role |
|---|---|---|---|
| `CITED_RAG_ENVIRONMENT` | `development` | `development` | `development`, `test`, or `production` |
| `CITED_RAG_API_KEY` | unset | `replace-me` | Bearer token for `/v1/*` |
| `CITED_RAG_LOG_LEVEL` | `INFO` | `INFO` | Python log level |
| `CITED_RAG_DEBUG` | `false` | `false` | Forced off when `ENVIRONMENT=production` |
| `CITED_RAG_CORRELATION_ID_HEADER` | `X-Correlation-ID` | omitted | Request and response header name |
| `CITED_RAG_DATABASE_URL` | unset | `postgresql+asyncpg://cited_rag:cited_rag@localhost:5433/cited_rag` | Async SQLAlchemy URL. Required for the API routes and the worker |
| `CITED_RAG_LOCAL_STORAGE_PATH` | `./data/objects` | `./data/objects` | Where original PDFs are written |
| `CITED_RAG_MAX_UPLOAD_BYTES` | `20971520` | `20971520` | Compressed upload cap, 20 MiB |
| `CITED_RAG_REDIS_URL` | unset | `redis://localhost:6379/0` | Required outside `ENVIRONMENT=test`. The worker reads this from the process environment only |
| `CITED_RAG_INGESTION_MAX_ATTEMPTS` | `3` | omitted | Attempt budget before the worker marks the version `FAILED` |
| `CITED_RAG_INGESTION_LEASE_SECONDS` | `30` | omitted | How long a running job holds its lease |
| `CITED_RAG_PARSER_BACKEND` | `pypdf` | `pypdf` | `pypdf` or `docling` |
| `CITED_RAG_CHUNK_TARGET_CHARS` | `1200` | `1200` | At least 32. Overlap must be smaller |
| `CITED_RAG_CHUNK_OVERLAP_CHARS` | `200` | `200` | Must be lower than the target |
| `CITED_RAG_QDRANT_URL` | unset | `http://localhost:6333` | Required for the worker. Queries return 503 `query_dependencies_unavailable` when it is unset |
| `CITED_RAG_QDRANT_COLLECTION` | `cited_rag` | `cited_rag` | One Qdrant collection for the process |
| `CITED_RAG_EMBEDDING_BACKEND` | `hash` | `hash` | Only `hash` is implemented |
| `CITED_RAG_EMBEDDING_MODEL` | `hash-v1` | `hash-v1` | Label stored with the vectors |
| `CITED_RAG_EMBEDDING_DIMENSION` | `32` | `32` | Hash vector width |
| `CITED_RAG_EMBEDDING_BATCH_SIZE` | `32` | `32` | Embed batch size |
| `CITED_RAG_INDEX_VERSION` | `v1` | `v1` | Payload stamped on each point |
| `CITED_RAG_SPARSE_ENCODER_BACKEND` | `lexical` | `lexical` | `lexical` or `bm42` |
| `CITED_RAG_SPARSE_ENCODER_NAME` | `lexical_tf_v1` | `lexical_tf_v1` | Overwritten from the backend (`lexical_tf_v1` or `fastembed-bm42`) |
| `CITED_RAG_SPARSE_ENCODER_VERSION` | `v1` | `v1` | Overwritten from the backend |
| `CITED_RAG_RETRIEVAL_TOP_K` | `20` | `20` | Hits requested from each search |
| `CITED_RAG_RRF_K` | `60` | `60` | Reciprocal-rank constant |
| `CITED_RAG_FUSED_TOP_K` | `20` | `20` | Candidates kept after fusion |
| `CITED_RAG_RERANKER_BACKEND` | `overlap` | `overlap` | Only `overlap` is implemented |
| `CITED_RAG_RERANK_TOP_N` | `10` | `10` | Candidates kept after rerank |
| `CITED_RAG_RERANKER_TIMEOUT_SECONDS` | `5` | `5` | |
| `CITED_RAG_MAX_EVIDENCE_ITEMS` | `8` | `8` | Evidence rows sent to the generator and returned in the trace |
| `CITED_RAG_TRACE_EVIDENCE_CHARS` | `2000` | omitted | Trace text is cut here. `truncated` is then true |
| `CITED_RAG_CONTEXT_TOKEN_BUDGET` | `1500` | `1500` | Rough budget for the evidence package |
| `CITED_RAG_GENERATION_BACKEND` | `heuristic` | `heuristic` | `heuristic` or `openai_compatible` |
| `CITED_RAG_GENERATION_BASE_URL` | `https://api.openai.com/v1` | same | Used only for the hosted backend |
| `CITED_RAG_GENERATION_MODEL` | `gpt-4o-mini` | `gpt-4o-mini` | Hosted model name |
| `CITED_RAG_GENERATION_API_KEY` | unset | commented out | Required when the backend is `openai_compatible`. Server-side only |
| `CITED_RAG_GENERATION_TIMEOUT_SECONDS` | `15` | `15` | |
| `CITED_RAG_JEV_SHADOW_ENABLED` | `false` | commented `false` | Shadow-only. The answer and the HTTP body stay the same |
| `CITED_RAG_JEV_BASE_URL` | `https://api.typesafe.ai` | commented | |
| `CITED_RAG_JEV_MODEL` | `typesafe/jev-1.13` | commented | |
| `CITED_RAG_JEV_API_KEY` | unset | commented | Required when shadow mode is on. `replace-me` is rejected |
| `CITED_RAG_JEV_TIMEOUT_SECONDS` | `2` | commented | |
| `CITED_RAG_MIN_RERANK_SCORE` | `0` | `0` | Abstain before generation when the best score is **below** this value. `0` does not treat a zero overlap score as weak |
| `CITED_RAG_QUERY_MAX_CHARS` | `4000` | `4000` | Longer questions are HTTP 413. The field also rejects anything over 20000 characters |
| `CITED_RAG_MAX_IN_FLIGHT_QUERIES` | `32` | `32` | How many queries run at once in one process |
| `CITED_RAG_LOG_SENSITIVE_CONTENT` | `false` | `false` | When false, question text is redacted in logs |
| `CITED_RAG_CORS_ALLOW_ORIGINS` | `*` | `*` | Comma-separated origin list. `*` allows any origin |

`ENVIRONMENT=production` refuses to start when the API key is missing or exactly `replace-me`, when the database, Redis, or Qdrant URL is empty, or when CORS is exactly `*`. The demo stays on `development`, so those checks are idle. Debug is forced off in production.

Optional extras, neither required for the handbook demo:

```bash
pip install -e ".[parser]"    # Docling, then CITED_RAG_PARSER_BACKEND=docling
pip install -e ".[sparse]"    # FastEmbed BM42, then CITED_RAG_SPARSE_ENCODER_BACKEND=bm42
```

The running default parser is `pypdf`. [ADR-001](docs/architecture/decisions/ADR-001-pdf-parser.md) still describes Docling as the primary parser.

Hosted generation, on the host process that reads `.env`:

```bash
CITED_RAG_GENERATION_BACKEND=openai_compatible
CITED_RAG_GENERATION_BASE_URL=https://api.openai.com/v1
CITED_RAG_GENERATION_MODEL=gpt-4o-mini
CITED_RAG_GENERATION_API_KEY=your-server-key
```

A missing key raises at startup. The app does not fall back to the heuristic. Put the key only in `.env` or the process environment, never in a `VITE_*` variable. Compose will keep the heuristic generator until those variables are written into `docker-compose.yml`.

Jev, when enabled, logs a shadow answerability score and does not change citations. It is off in `.env.example`.

## Tests

No Docker:

```bash
ruff check .
ruff format --check .
mypy src
pytest tests/unit
python -m cited_rag.evaluation
python -m cited_rag.evaluation --matrix
cd web && npm ci && npm test && npm run build
```

`pytest` with no database URL runs the unit tests, runs `tests/integration/test_startup.py` (health without Postgres), and skips the rest. One unit test skips when the Docling extra is not installed.

Web browser tests mock `http://localhost:8000`, so they do not need the API. CI runs them on Node 22. On Node 24, Playwright 1.52.0 (`web/package-lock.json`) hangs in `npm run test:e2e` until you disable its TypeScript loader:

```bash
cd web
npx playwright install chromium
PW_DISABLE_TS_ESM=1 npm run test:e2e
```

Integration tests need Docker. They run `alembic downgrade base` and then upgrade again, which drops every table in the target database. Compose creates only the database `cited_rag`. Create a disposable one first:

```bash
docker compose up -d postgres qdrant
docker compose exec postgres psql -U cited_rag -d cited_rag -c 'CREATE DATABASE cited_rag_test;'
CITED_RAG_ALLOW_DESTRUCTIVE_TESTS=1 \
CITED_RAG_DATABASE_URL=postgresql+asyncpg://cited_rag:cited_rag@localhost:5433/cited_rag_test \
CITED_RAG_QDRANT_URL=http://localhost:6333 \
pytest tests/integration
```

Without `CITED_RAG_ALLOW_DESTRUCTIVE_TESTS=1` the Postgres tests skip. Without `CITED_RAG_QDRANT_URL`, the Qdrant modules skip and the Postgres modules still run. Point this URL at `cited_rag_test`, not at the app database `cited_rag`. CI uses port 5432 and the database name `cited_rag` because that job's Postgres is thrown away (`.github/workflows/ci.yml`, job `integration-postgres`). The `compose-smoke` job builds the stack and probes `/health`, `/ready`, and the console.

## Troubleshooting

| What you see | What is going on |
|---|---|
| `docker: command not found` | Docker is missing. Postgres, Redis, and Qdrant are not provided another way. Unit tests, evaluation, and `npm test` / `npm run build` still run. The API will not. |
| `python3.12: command not found` | Use `python3 -m venv .venv` after `python3 --version` shows 3.12 or newer. |
| `uvicorn` exits before `/health` | Outside tests, a missing `CITED_RAG_REDIS_URL` raises `RuntimeError` during startup. A URL that nothing accepts raises `QueueError: failed to connect to redis`. Start Redis, or start the Compose Redis service. `ENVIRONMENT=test` with no Redis URL uses a memory queue that only stores job ids, so uploads stay `QUEUED`. |
| `GET /ready` is 503 | Read `detail.reason`. `database` means Postgres or a missing database URL. `storage` means `CITED_RAG_LOCAL_STORAGE_PATH` is not writable. `qdrant` means `{CITED_RAG_QDRANT_URL}/readyz` failed. `redis` means `PING` failed. Qdrant and Redis are checked only when their URLs are set. |
| Document stays `QUEUED` | The worker is not running, or it is listening on a different Redis than the API. Export `CITED_RAG_REDIS_URL` for `arq` when `.env` is not the default `redis://localhost:6379/0`. If enqueue failed after the row was saved, the API returned 503 `queue_unavailable` and a second upload of the same file stays `QUEUED` and does not enqueue. |
| Ask returns 503 `sparse_retrieval_error` or `dense_retrieval_error` | Both searches returned hits and loaded chunks on one database session. `/ready` can still be ok. This is the query route on this revision. |
| Hosted generation stays on `heuristic` under Compose | Container env is hardcoded in `docker-compose.yml`. `.env` is not loaded there. Run `uvicorn` on the host, or add the variables to the compose file. |
| `pytest tests/integration` errors with "database does not exist" or connection refused | Create `cited_rag_test` on port 5433 (see [Tests](#tests)) and export `CITED_RAG_ALLOW_DESTRUCTIVE_TESTS=1`. |
| `npm run test:e2e` sits with no output on Node 24 | Playwright 1.52.0. Run `PW_DISABLE_TS_ESM=1 npm run test:e2e`, or use Node 22 as CI does. |
| PDF becomes `FAILED` / `PDF_UNSUPPORTED` | No extractable text. Scanned and image-only PDFs are rejected. There is no OCR. |
| A short PDF of dashes or non-Latin text fails the whole file | The lexical encoder keeps `[A-Za-z0-9_]+` tokens only. A chunk with none fails ingestion, so the English pages in that file never become `READY`. |

## Limitations

- PDF only. One shared API key, so one tenant. One Qdrant collection name for the process.
- The heuristic generator is a word-overlap quoter, and hash embeddings are a local stand-in for a semantic model. Paraphrases often abstain.
- Citation checking requires the evidence id to be one the app supplied, and then copies that record's pages. It does not compare the sentence to the page text. The heuristic can attach every chunk whose word overlap is at least half the best chunk's score. There is no citation repair.
- `CITED_RAG_MIN_RERANK_SCORE` defaults to `0`, so a zero overlap score still reaches the generator. The heuristic then abstains with `MODEL_ABSTENTION`.
- The golden set is two cases. The table above is reproducible on this code. It is not a hosted-model comparison.
- The chat does not use earlier turns.
- Upload size is capped at 20 MiB of compressed bytes. There is no separate cap on extracted characters.
- Compose publishes Postgres (`cited_rag` / `cited_rag` on port 5433), Redis with no password on 6379, and Qdrant with no API key on 6333. That is a local teaching stack.
- `docs/operations/deployment.md` still says `/ready` checks only Postgres and disk, and that secrets in `.env` are what the containers run. This README matches the code: `/ready` also checks Redis and Qdrant when those URLs are set, and Compose does not load `.env`.

## Where to read next

- Product: [`docs/product/PRD.md`](docs/product/PRD.md), [`docs/product/glass-box-console.md`](docs/product/glass-box-console.md)
- Architecture: [`docs/architecture/HLD.md`](docs/architecture/HLD.md), [`docs/architecture/LLD.md`](docs/architecture/LLD.md), [`docs/architecture/decisions/`](docs/architecture/decisions/README.md) (locked choices in [ADR-011](docs/architecture/decisions/ADR-011-v1-locked-policies.md))
- Diagrams: [`docs/architecture/diagrams/`](docs/architecture/diagrams/README.md)
- Evaluation: [`docs/evaluation/evaluation-strategy.md`](docs/evaluation/evaluation-strategy.md), [`reports/v1-defaults.md`](reports/v1-defaults.md)
- Operations: [`docs/operations/deployment.md`](docs/operations/deployment.md), [`docs/operations/failure-scenarios.md`](docs/operations/failure-scenarios.md)
- Build log and lessons: [`implementation/`](implementation/README.md), [`Learning/`](Learning/README.md)

`implementation/README.md` still says the UI is planned. The console and the chat are in `web/` on this revision.

Application code is `src/cited_rag/`. License: [MIT](LICENSE). Branches and pull requests, never a direct push to `main`: [`AGENTS.md`](AGENTS.md).
