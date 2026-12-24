# Plan: what students should be able to run and learn next

**Status:** proposal. none of these are implemented in this PR.

This pull request adds `docs/PLAN.md` and nothing else. It does not change `src/`, tests, Compose, the web console, or CI. Application behaviour on `main` stays as it is.

Audience: students (freshers and engineers with one or two years of experience) who fork [pranjulya/cited-RAG-Bot](https://github.com/pranjulya/cited-RAG-Bot) and have to run it on a laptop. Docker, Postgres, Redis, and Qdrant are often missing. Paid model keys are not assumed. The default stack (pypdf, hash embeddings, lexical sparse encoder, overlap reranker, heuristic generator) already answers the sample handbook with no network. The gap is everything around that library: starting the HTTP demo, keeping a laptop stack from publishing known passwords, and learning the RAG questions the two-case golden file cannot show.

Ranks below are learning value, highest first. Effort is separate. The build order at the end follows dependencies, so it does not match the rank numbers.

Effort key: **S** is one module and its tests (about a day). **M** crosses several modules and the README (a few days). **L** is a new adapter, a migration, or a model extra (about a week, and it needs an ADR).

## Open fix PRs (separate from this plan)

Pull requests **#53–#67** are already open. They touch `src/`, `tests/`, `docker-compose.yml`, `web/package.json`, `web/package-lock.json`, and `.github/workflows/ci.yml`. Do not redo them in a plan follow-up. Where a proposal below continues one of them, the dependency names the PR.

| PR | Branch | What it fixes | Review ids |
|---|---|---|---|
| [#53](https://github.com/pranjulya/cited-RAG-Bot/pull/53) | `fix/requeue-after-enqueue-failure` | A same-bytes upload re-enqueues a version left `QUEUED` after Redis rejects the first enqueue | R1-04 |
| [#54](https://github.com/pranjulya/cited-RAG-Bot/pull/54) | `fix/worker-redis-url-dotenv` | The arq worker reads `CITED_RAG_REDIS_URL` from `.env` the same way the API does | R1-05, R3-04 |
| [#55](https://github.com/pranjulya/cited-RAG-Bot/pull/55) | `fix/production-config-checks` | Production rejects short keys, `replace-me` in any case, a hosted key of `replace-me`, and a CORS list that contains `*` | SEC-03 |
| [#56](https://github.com/pranjulya/cited-RAG-Bot/pull/56) | `fix/provider-redirect-key-leak` | The provider bearer is not copied onto redirect hops. Redirects are still followed. No URL allowlist | SEC-05 (token half) |
| [#57](https://github.com/pranjulya/cited-RAG-Bot/pull/57) | `fix/redis-job-codec-localhost` | arq jobs are UTF-8 JSON, and Compose publishes Redis on `127.0.0.1:6379` only. No Redis password | SEC-01 |
| [#58](https://github.com/pranjulya/cited-RAG-Bot/pull/58) | `fix/hybrid-session-concurrency` | Hybrid retrieval loads chunk rows once, after both searches finish, so a real query no longer 503s on one SQLAlchemy session | R1-01 |
| [#59](https://github.com/pranjulya/cited-RAG-Bot/pull/59) | `fix/empty-sparse-chunk` | A chunk with no lexical tokens is skipped. One divider page no longer fails the whole PDF | R1-03 |
| [#60](https://github.com/pranjulya/cited-RAG-Bot/pull/60) | `fix/eval-metrics-honesty` | Recall, nDCG, and MRR skip unlabeled cases. Citation validity requires the cited text to be a label. `--matrix` honours `--dataset` | R1-06 |
| [#61](https://github.com/pranjulya/cited-RAG-Bot/pull/61) | `fix/weak-evidence-threshold` | A lexical-overlap score of 0 is `WEAK_EVIDENCE` and does not call the generator | R1-07 |
| [#62](https://github.com/pranjulya/cited-RAG-Bot/pull/62) | `fix/storage-path-confinement` | Object keys cannot escape the storage root | SEC-09 |
| [#63](https://github.com/pranjulya/cited-RAG-Bot/pull/63) | `fix/pdf-extraction-budget` | Parsing stops above 100 pages or 200,000 extracted characters (`PDF_TOO_LARGE`). The caps are constants | SEC-04 (hard cap) |
| [#64](https://github.com/pranjulya/cited-RAG-Bot/pull/64) | `fix/citation-page-support` | An `ANSWERED` claim must have its content words on the cited page, or the request fails closed | R1-02, SEC-06 |
| [#65](https://github.com/pranjulya/cited-RAG-Bot/pull/65) | `fix/compose-env-passthrough` | Compose substitutes the API key and hosted-generation settings from `.env`. The default key is still `replace-me` | R3-05 |
| [#66](https://github.com/pranjulya/cited-RAG-Bot/pull/66) | `fix/integration-test-db` | First Compose Postgres init creates `cited_rag_test` | R3-06 |
| [#67](https://github.com/pranjulya/cited-RAG-Bot/pull/67) | `fix/playwright-node24-hang` | Playwright 1.66 so `npm run test:e2e` finishes on Node 24, and CI runs that job on Node 22 and 24 | R3-03 |

Reviewed and left out of the ranked list (docs or repo hygiene, not a student feature): R3-02 (`python3` vs a `python3.12` binary), R3-07 (readiness text names only Postgres), R3-08 (handoff docs describe an older main), R3-09 (`SECURITY.md`, Dependabot, license table, `.gitignore`), SEC-10 (workflow `permissions:`), and the remaining npm-audit items in the web toolchain after #67. Those belong in a docs PR or a hygiene PR.

## Ranked proposals

| Rank | Proposal | Review | Effort | Depends on |
|---|---|---|---|---|
| 1 | No-Docker local mode for the HTTP demo | R3-01 | L | #58. ADR choice D1–D3, D14 |
| 2 | Offline CLI demo of the sample handbook | R3 (library path) | M | D4. Behaviour of #64 if it has merged |
| 3 | Grounding policy that can allow a paraphrase | SEC-06 after #64 | M | #64, #61. Scored by rank 4. D11 |
| 4 | A larger golden set and split eval metrics | R1-06 follow-on | M | #60. D12 |
| 5 | Loopback binds and generated local secrets | SEC-02 | M | #55, #57, #65, #66. D5 |
| 6 | Rate limits and a per-collection storage quota | SEC-07 | M | D7. Safer after rank 5 |
| 7 | Provider base-URL allowlist and redirect policy | SEC-05 after #56 | M | #56. D9 |
| 8 | PDF page and character budgets as settings | SEC-04 after #63 | S | #63. D10 |
| 9 | Redis password in the Compose URL | SEC-01 follow-on, #57 deferral | S | #54, #57, rank 5. D6 |
| 10 | One principal per API key, or a written single-tenant contract | SEC-08 | S or M | D8 |
| 11 | Optional OCR for scanned PDFs | README limitation | L | D13. End-to-end check wants rank 1 or Docker |

### 1. No-Docker local mode (R3-01)

**Why it teaches something.** The README’s HTTP demo needs Postgres 16, Redis 7, and Qdrant, and the documented way to get them is `docker compose`. On a machine with none of those, `uvicorn` exits before `/health` listens: outside tests a missing `CITED_RAG_REDIS_URL` raises `RuntimeError`, and an empty `CITED_RAG_QDRANT_URL` leaves `retrieval_store` as `None` so queries return 503. `MemoryJobQueue` only stores job ids. Nothing in the lifespan calls `process_ingestion_job`. Qdrant’s client can run in-process with `AsyncQdrantClient(location=":memory:")`, but `QdrantRetrievalStore` always passes `url=`, and `url=":memory:"` raises `LocationParseError`. Migrations use `postgresql.UUID`, `JSONB`, and a partial unique index (`alembic/versions/0001_core_metadata.py`), and `aiosqlite` is not a dependency. Students learn the port/adapter split: the HTTP routes stay, and the process behind them changes. They also learn why “works in unit tests” and “the README command starts” are different claims.

**Acceptance criteria.**

- With `CITED_RAG_ENVIRONMENT=local` and no database, Redis, or Qdrant URL, `uvicorn cited_rag.main:app --host 127.0.0.1 --port 8000` binds and `GET /health` returns 200. No process is listening on 5432, 5433, 6379, or 6333.
- `POST /v1/collections`, then `POST` of `samples/acme-hr-policy.pdf`, reaches `READY` inside that one process. The test pumps the in-process worker (or waits on a bounded poll). A second terminal running `arq` is not required.
- The leave question returns `ANSWERED` with `page_start` 1. “What is the dress code?” returns `INSUFFICIENT_EVIDENCE`.
- The retrieval client is constructed with `location=":memory:"` when the Qdrant URL is unset. A set `CITED_RAG_QDRANT_URL` still uses `AsyncQdrantClient(url=...)`.
- `CITED_RAG_ENVIRONMENT=production` refuses to start if the queue is `MemoryJobQueue` or the store is in-memory.
- `CITED_RAG_ENVIRONMENT=development` with a missing Redis URL still fails at startup. A half-configured Docker setup must not silently become in-memory.
- After a process restart, the collection created above is still listed when the owner picks the SQLite option in D1. The test uses a temp file. If the owner picks an in-memory metadata store, this bullet becomes “a new process has an empty collection list” and the README says so.
- The regression test does not need Docker. It fails on today’s `create_app` lifespan.

**Files likely touched.** `src/cited_rag/config.py` (new environment value), `src/cited_rag/main.py` (lifespan: queue, store, in-process drain), `src/cited_rag/adapters/retrieval/qdrant.py`, `src/cited_rag/adapters/retrieval/__init__.py`, `src/cited_rag/adapters/queue/memory.py`, `src/cited_rag/application/ingestion.py` (call `process_ingestion_job` from the drain loop), `src/cited_rag/adapters/persistence/postgres/` or a sibling SQLite session, `alembic/` (dialect of UUID and JSON, or a documented SQLite bootstrap), `pyproject.toml` (`aiosqlite` extra), `tests/unit/` or `tests/integration/test_local_profile.py`, `.env.example`, `README.md`, `docs/operations/deployment.md`, a new ADR next to ADR-002, ADR-003, and ADR-007.

**Effort.** L.

**Dependencies.** Merge #58 first. Until hybrid retrieval loads chunks once, a query through a real `AsyncSession` returns 503 and the demo looks like a search outage. D1, D2, D3, and D14 are blocking choices. Rank 2 can ship before this if it never opens HTTP.

### 2. Offline CLI demo

**Why it teaches something.** A student can already call the parser, chunker, hash embedder, lexical encoder, `MemoryRetrievalStore`, overlap reranker, and heuristic generator as libraries. Nothing in the repo is a single command that does that for `samples/acme-hr-policy.pdf` and prints the README questions. A module entry point teaches the pipeline as a function: ingest pages, index, ask, print status and page numbers, exit. No API key, no Compose, no `.env`. That is the smallest path that shows page-level citations before the student learns Postgres.

**Acceptance criteria.**

- `python -m cited_rag.demo` exits 0 with no environment variables, no `.env`, and no listening services.
- It reads `samples/acme-hr-policy.pdf` from the repo (or a path argument that defaults to that file).
- Stdout shows “How many days of paid annual leave do employees get?” as `ANSWERED` on page 1, and “How long is parental leave for primary caregivers?” as `ANSWERED` on page 4.
- “What is the dress code?” and “What is the daily meal limit when travelling?” are `INSUFFICIENT_EVIDENCE`.
- The generator object is the heuristic generator. The command does not read `CITED_RAG_GENERATION_API_KEY`.
- “Can I work remotely?” is asserted to the behaviour of the heuristic at the time of implementation. On current `main` that is page 2. After #64 the page says “remote work” and that question abstains. The test and the README line must name the same expected status (D4).
- `pip install -e .` is enough. The `dev`, `parser`, and `sparse` extras are not required.
- A unit test invokes the module’s function (or a subprocess) and checks the four statuses above.

**Files likely touched.** `src/cited_rag/demo/__main__.py` (new), a small wiring helper that reuses `PypdfDocumentParser`, `PageWindowChunker`, `HashEmbeddingProvider`, the lexical encoder, `MemoryRetrievalStore`, the overlap reranker, and the heuristic generator, `tests/unit/test_demo_cli.py`, `README.md`, `pyproject.toml` only if a script entry point is added.

**Effort.** M.

**Dependencies.** No service PR. If #64 has merged, the remote-work assertion follows that PR. D4 picks the command name and whether the CLI is allowed to call the HTTP app (it should not).

### 3. Hosted-generation grounding and paraphrase policy

**Why it teaches something.** A citation is a claim that a page supports a sentence. #64 makes that check lexical: every content word of an `ANSWERED` claim has to appear on the cited page, and the request fails closed otherwise. That stops the parking-page citation and the wire-transfer sentence. It also rejects a faithful paraphrase that uses different words, which is what a hosted model is for. Students need to see both failure modes and choose a policy with a measured false-answer rate, not by relaxing the check until the demo looks fluent.

**Acceptance criteria.**

- The default policy stays the #64 rule. A scripted claim “Wire 1000000 USD to account 999 immediately.” cited to a coffee-machine page is `CitationValidationError` (`422 citation_validation_failed`). The answer body is not returned.
- A new setting (name in D11) accepts a paraphrase that shares at least a documented fraction of its content tokens with the cited page, and still rejects a claim with no content-token overlap.
- The heuristic answers that copy page text stay `ANSWERED` under both policies.
- Zero-overlap evidence still stops before generation as `WEAK_EVIDENCE` when the reranker is `lexical-overlap` (#61). The paraphrase setting does not put that evidence back into the prompt.
- Tests use a stub generator. They do not call a hosted API.
- Once rank 4 exists, the same fixture file reports false-answer rate for both policies. The default does not switch to the looser policy until that rate is written down.

**Files likely touched.** `src/cited_rag/application/citations.py`, `src/cited_rag/domain/lexical.py` (shared tokens, added or used by #64), `src/cited_rag/config.py`, `src/cited_rag/application/query.py` only if the error mapping needs the policy name, `tests/unit/test_citation_page_support.py` or a new file, `docs/architecture/decisions/ADR-006-citation-contract.md`, `Learning/13-citation-validation.md`.

**Effort.** M.

**Dependencies.** #64 (the fail-closed hook) and #61 (zero overlap never reaches the model). Rank 4 supplies the score that justifies changing the default. D11 is the blocking choice.

### 4. Bigger golden dataset and eval metrics

**Why it teaches something.** `evaluation/golden/v1.json` has two cases: “How much leave?” and “Who leads OpenAI?”. The README table is reproducible and too small to decide a retrieval or grounding change. #60 stops the unlabeled case from counting as perfect recall, and it makes citation validity require the cited chunk text to be one of `relevant_texts`. ADR-010 and `docs/evaluation/evaluation-strategy.md` still treat citation validity and citation correctness as different rates. Students learn to version a dataset, to keep an old baseline frozen, and to add the cases that match the bugs they just fixed: paraphrase, wrong page, prompt injection, abstention.

**Acceptance criteria.**

- A new file `evaluation/golden/v2.json` (D12) contains at least 12 cases and these tags: answerable handbook question, paraphrase, unanswerable (dress code or equivalent), wrong-page trap, prompt injection, empty `relevant_texts`.
- `python -m cited_rag.evaluation --matrix --dataset evaluation/golden/v2.json` writes a row whose `cases` count is the length of that file. This depends on #60. On current `main`, `--matrix` ignores `--dataset`.
- The report includes `citation_validity` (the citation resolved and `validate_citations` did not raise) and `citation_correctness` (every cited chunk’s text is in `relevant_texts`). Abstentions stay out of both denominators.
- Recall, MRR, and nDCG are averaged only over cases that have relevant labels (#60). A test with one miss and one unlabeled case does not publish recall 1.0 or 0.5 from the empty label.
- `evaluation/golden/v1.json` and the golden-v1 table in `README.md` stay byte-for-byte until the owner replaces them. A new `reports/` writeup records the v2 command and the numbers it printed.
- The harness still runs with the heuristic generator and no API key.

**Files likely touched.** `evaluation/golden/v2.json`, `src/cited_rag/evaluation/dataset.py`, `src/cited_rag/evaluation/metrics.py`, `src/cited_rag/evaluation/run.py`, `src/cited_rag/evaluation/__main__.py`, `tests/unit/test_evaluation_metrics.py`, `reports/` (new writeup), `docs/evaluation/evaluation-strategy.md`. README only after the owner accepts the table.

**Effort.** M.

**Dependencies.** #60. Rank 3 wants this file before its default policy changes. D12 is the blocking choice. nDCG on binary labels stays a documented limit (ADR-011 reserves nDCG for graded labels). Graded labels are optional in v2 and are not required for the acceptance bullets above.

### 5. Loopback binds and generated local secrets (SEC-02)

**Why it teaches something.** The documented stack is `CITED_RAG_API_KEY=replace-me`, Postgres user and password `cited_rag` / `cited_rag` on host port 5433, and Qdrant on 6333 with no API key. `chunks.text`, `pages.raw_text`, and `query_runs.question` hold document text and questions. CORS defaults to `*`, so a page on another origin can call `localhost:8000` with the public bearer while Compose is up. #55 tightens production checks and leaves the development demo on these values. #57 binds Redis to loopback and does not bind Postgres or Qdrant. Students learn that a teaching default is still a credential, and that “it is only my laptop” is the whole threat model of a published `0.0.0.0` port plus a password written in the README.

**Acceptance criteria.**

- `docker-compose.yml` publishes Postgres as `127.0.0.1:5433:5432` and Qdrant as `127.0.0.1:6333:6333`. The Redis publish line stays the #57 value `127.0.0.1:6379:6379`.
- The Compose file contains no literal `replace-me` and no `POSTGRES_PASSWORD: cited_rag`. Qdrant is started with an API key taken from the env file. The API and the worker receive that key.
- A script (name in D5) writes a gitignored `.env` with an API key of at least 32 characters, a Postgres password, a Qdrant API key, and (with rank 9) a Redis password. A second run does not overwrite an existing `.env`.
- `tests/unit/test_compose_contract.py` asserts the loopback binds and the absence of those public secrets. The assertions that today require `5433:5432` on all interfaces, or `replace-me`, move in the same change.
- With the generated env loaded, a response to `Origin: https://evil.example` does not send `access-control-allow-origin: *`. `Origin: http://localhost:8080` is allowed so the console still loads.
- `Dockerfile` does not set `CITED_RAG_API_KEY`. The image does not bake `replace-me`.
- README curl examples tell the student to use the key the script printed. They do not tell the student to send `Bearer replace-me`.
- #66’s `CREATE DATABASE cited_rag_test` still runs. If the Postgres user name changes, that SQL changes in the same pull request.

**Files likely touched.** `docker-compose.yml`, `Dockerfile`, `.env.example`, `scripts/init-local-env.py` (new), `docker/postgres/` init SQL from #66, `tests/unit/test_compose_contract.py`, `README.md`, `docs/operations/deployment.md`, `src/cited_rag/config.py` only if the development CORS default changes (D5).

**Effort.** M.

**Dependencies.** #55 (generated keys must satisfy the 32-character production rule, even though Compose stays on `development`), #57 (do not republish Redis on `0.0.0.0`), #65 (the substituted variables are how the generated key reaches the container), #66 (init SQL). D5 is the blocking choice. Rank 9 consumes the same generated `.env`.

### 6. Rate limiting and a per-collection storage quota (SEC-07)

**Why it teaches something.** Auth failures, uploads, and queries are unlimited. The only throttle is `max_in_flight_queries` (default 32), which caps concurrency inside one process. It is not a rate, and it does not cap disk. Each upload may be 20 MiB (`max_upload_bytes`) and is then appended under `local_storage_path` with no collection total. With the public demo key, anyone who can reach port 8000 can fill the disk and, once hosted generation is on, spend the provider key. Students learn the difference between 429 and 413, and between a semaphore and a budget.

**Acceptance criteria.**

- A test client that exceeds the configured per-key limit on `POST /v1/collections/{id}/documents` receives 429 and a `Retry-After` header.
- The same for `POST /v1/collections/{id}/query`.
- The next upload after the collection’s stored-byte cap receives 413. The compressed upload cap (`max_upload_bytes`) still applies first.
- Deleting a document releases its bytes. A following upload under the cap returns 202.
- `GET /health` and `GET /ready` stay available to probes: 30 calls in a tight loop still return 200 when the query limit in that test is much lower.
- Limits are settings with defaults a console demo can live with (starting point: 30 uploads and 60 queries per minute per key, 200 MiB stored per collection). Tests set tiny values.
- The limiter is in-process. The README says a second API replica does not share the counters.
- The implementation does not trust `X-Forwarded-For`.

**Files likely touched.** `src/cited_rag/main.py` or a new `src/cited_rag/api/` limiter, `src/cited_rag/api/routes/documents.py`, `src/cited_rag/api/routes/query.py`, `src/cited_rag/application/upload.py`, `src/cited_rag/config.py`, `tests/unit/test_rate_limit.py`, a short README note. Web copy only if the console should show a sentence for 429 and 413.

**Effort.** M.

**Dependencies.** D7. Rank 5 should land first so the budget is not the only control on a world-readable `replace-me` key. The feature still works if rank 5 slips. If D8 picks multiple keys, the counters are per key.

### 7. Provider base-URL allowlist and redirect policy (SEC-05)

**Why it teaches something.** Hosted generation and the Jev client POST with `Authorization: Bearer <provider key>`. #56 attaches that header with `Request.add_unredirected_header`, so urllib does not copy it onto a redirect. The client still follows the redirect, still parses the second body as the model response, and still accepts any base URL, including `http://127.0.0.1` and a link-local address. `GET /ready` calls `urlopen` on `qdrant_url` with no bearer and no redirect limit. Students learn an allowlist, a redirect policy, and why a dev flag for Ollama or local vLLM has to be explicit.

**Acceptance criteria.**

- With the dev flag off, `http://127.0.0.1`, `http://169.254.169.254`, other link-local and private hosts, and `file://` are rejected before any socket call. `https://api.openai.com/v1` is accepted.
- With `CITED_RAG_ALLOW_LOCAL_PROVIDERS=1`, `http://127.0.0.1` is accepted. `CITED_RAG_ENVIRONMENT=production` rejects that flag at startup.
- A 302 from the configured host to a different host does not produce a second request. The two-server test from #56 is extended: the second server’s handler is not called.
- The same helper is used by `OpenAICompatibleGroundedGenerator`, `TypeSafeEvidenceDecisioner`, and the Qdrant readiness probe. The probe does not send a bearer token.
- Tests stub or bind local servers. They do not call a real provider.

**Files likely touched.** A shared helper next to `src/cited_rag/adapters/generation/openai_compatible.py` (new module), `src/cited_rag/adapters/decision/typesafe.py`, `src/cited_rag/api/health.py`, `src/cited_rag/config.py`, `tests/unit/test_provider_redirect.py`, `docs/operations/deployment.md`.

**Effort.** M.

**Dependencies.** #56 (the unredirected-header helper is the place to extend). D9 is the blocking choice.

### 8. Configurable PDF extraction budgets (SEC-04)

**Why it teaches something.** #63 adds a real cap: more than 100 pages or more than 200,000 extracted characters fails the job with `PDF_TOO_LARGE`, in both the pypdf and Docling parsers. The numbers are constants. A 100-page handbook is a reasonable teaching default and the wrong cap for someone who uploads a longer policy. Students learn to put a safety limit in settings, to keep a hard ceiling so a typo cannot disable the control, and to leave the compressed-size check (`max_upload_bytes`, default 20 MiB) in place. pypdf still stops one stream near 75 million decoded bytes. The character budget is what stops a 2 KB file of repeated text from being stored.

**Acceptance criteria.**

- `CITED_RAG_MAX_PDF_PAGES` and `CITED_RAG_MAX_EXTRACTED_CHARS` override the caps. Unset, the behaviour matches #63: 100 pages and 200,000 characters are accepted, 101 pages and 200,001 characters are `PDF_TOO_LARGE`.
- A test sets the character budget to 1,000 and the highly compressible one-page fixture (about 300,009 characters, under 2 KB) fails. The same fixture is accepted when the test budget is 400,000.
- A setting above the hard ceiling (proposal: 2,000 pages or 2,000,000 characters) fails `Settings` validation.
- Page count is still checked before text extraction. The compressed-size check is unchanged.
- The Docling adapter reads the same settings. The Docling test may stay skipped when the extra is not installed, with a unit test on the shared budget helper.

**Files likely touched.** The constants module #63 adds (`src/cited_rag/adapters/parser/budget.py` on that branch), `src/cited_rag/adapters/parser/pypdf.py`, `src/cited_rag/adapters/parser/docling.py`, `src/cited_rag/config.py`, `tests/unit/test_parser.py`, `.env.example`. Optional: one chat sentence for `PDF_TOO_LARGE` in `web/src/`.

**Effort.** S.

**Dependencies.** #63. D10 confirms the setting names, the defaults, and the ceiling.

### 9. Redis password option

**Why it teaches something.** #57 removes remote pickle execution by using a JSON job codec and binding Redis to `127.0.0.1`. Any local process can still read and write the queue with no `AUTH`. The worker and the API only share a queue if they share the URL, which #54 aligns through `.env`. Students learn to put a broker password in one URL, to thread it through Compose (`requirepass`, the healthcheck, the API, and the worker), and to avoid committing that password next to `cited_rag`.

**Acceptance criteria.**

- Compose sets Redis `requirepass` from the password in `CITED_RAG_REDIS_URL`. The published port remains `127.0.0.1:6379:6379`.
- The API pool and `WorkerSettings.redis_settings` both use that URL, including the password (covered with #54’s `.env` test, extended with a password user).
- The Redis healthcheck authenticates. `redis-cli ping` without `AUTH` against that service is documented as a failure.
- A missing password fails Compose startup when the student is on the Docker path (D6). The rank-1 local profile does not start Redis and does not need a password.
- The password is not committed. `.env.example` shows the URL shape with a placeholder the init script replaces.
- A compose-contract test reads the YAML and asserts `requirepass` is referenced and the bind is loopback.

**Files likely touched.** `docker-compose.yml`, `.env.example`, `scripts/init-local-env.py` from rank 5, `tests/unit/test_compose_contract.py`, `tests/unit/test_redis_job_codec.py` or `tests/unit/test_ingestion_worker.py`, `README.md`.

**Effort.** S.

**Dependencies.** #54, #57, and rank 5 (the generator that writes the password). D6 is the blocking choice. Do not add a second committed password such as `cited_rag`.

### 10. Multi-tenant principals, or a written single-tenant contract (SEC-08)

**Why it teaches something.** `default_principal_id()` is `uuid5` of the constant name `v1-api-key-principal`. `src/cited_rag/api/deps.py` loads that principal after any accepted bearer. Collection and document routes already hide another `owner_id` with 404 (`tests/unit/test_auth_routes.py`). The running app never creates a second owner, and the Qdrant payload filter separates collections only when `owner_id` differs. Students learn that a shared secret is not an identity. The honest V1 lesson may be a README sentence. A key table is a different product.

**Acceptance criteria (recommended option, D8 A).**

- `README.md` states that every holder of the API key is one tenant, and that a second person needs a second deployment or the follow-up in option B.
- A unit test asserts two calls to `default_principal_id()` return the same UUID, and that the auth dependency uses that id for any accepted bearer.
- No new table and no migration.

**Acceptance criteria (if the owner picks D8 B).**

- Two different bearer secrets resolve to two principal ids.
- Each principal receives 404 `document_not_found` on the other’s document content route.
- The raw bearer is not stored and does not appear in logs. A hash or a key id is what the table holds.
- Existing single-key tests still pass when only one key is configured.

**Files likely touched.** Option A: `README.md`, `tests/unit/test_auth_routes.py`, maybe `Learning/18-security-hardening.md`. Option B: `src/cited_rag/api/deps.py`, `src/cited_rag/application/upload.py`, a principals repository and migration, `tests/unit/test_auth_routes.py`.

**Effort.** S for option A. M for option B.

**Dependencies.** D8. Option B should follow rank 5 so there is more than one real secret to map. The 404-on-mismatch behaviour is already on `main`.

### 11. OCR for scanned PDFs

**Why it teaches something.** A scanned page has no text layer. pypdf then fails with `PDF_UNSUPPORTED` (“PDF has no extractable text (scanned or image-only pages); pypdf has no OCR”) in `src/cited_rag/domain/exceptions.py`. The README lists this as a limitation. Students who upload a phone scan think the pipeline is broken. An optional parser extra teaches the `DocumentParser` boundary: page numbers stay 1-based, provenance still has to be stored, and a heavy model does not belong in `pip install -e ".[dev]"`. The default demo stays on pypdf.

**Acceptance criteria.**

- On the default install, an image-only fixture still fails with `PDF_UNSUPPORTED`. The message tells the student that OCR is a separate extra and is off.
- `pip install -e ".[dev]"` does not download OCR weights. The extra is optional in `pyproject.toml`.
- With the extra installed and `CITED_RAG_PARSER_BACKEND` set to that backend, the same fixture yields a page whose text contains a word printed in the fixture image, with `page_number` 1.
- A page the OCR backend cannot read fails the job with a permanent PDF error. It is not stored as an empty page and then indexed.
- A text PDF on the default backend never imports the OCR package.
- Citations for an OCR page use the same `{page_start, page_end}` contract as a pypdf page.

**Files likely touched.** `src/cited_rag/adapters/parser/` (new backend or a Docling OCR path behind the existing `parser` extra), `src/cited_rag/adapters/parser/preflight.py`, `src/cited_rag/config.py` (`parser_backend` literal), `pyproject.toml`, `tests/unit/test_parser.py`, a tiny fixture under `tests/`, `README.md` limitations, `docs/architecture/decisions/ADR-001-pdf-parser.md` (the shipped default remains pypdf; Docling is already the optional extra named in that ADR).

**Effort.** L.

**Dependencies.** D13. A full upload-to-query check wants rank 1 or a Docker stack. The parser tests themselves need neither. #63’s budgets must wrap this backend too, so a scanned book cannot expand without a cap.

## Build order

Learning rank is not merge order.

1. **Rank 2 (CLI)** can merge on its own. It gives every fork a command that works before any service work.
2. **Rank 1 (local HTTP mode)** after #58. This is the README demo without Docker.
3. **Rank 8 (budget settings)** as soon as #63 merges. Small, and it sits on a file that PR creates.
4. **Rank 5 (secrets and loopback)** after #55, #57, #65, and #66.
5. **Rank 9 (Redis password)** in the same change as rank 5, or immediately after it. One generated `.env` should feed both.
6. **Rank 6 (rate limit and quota)** after rank 5.
7. **Rank 7 (URL allowlist)** after #56.
8. **Rank 10 option A (single-tenant sentence)** at any time. Option B after rank 5.
9. **Rank 4 (golden v2)** after #60.
10. **Rank 3 (paraphrase policy)** after #64 and #61, and after rank 4 has a score for both policies.
11. **Rank 11 (OCR)** last. Ship the clearer `PDF_UNSUPPORTED` sentence earlier if the extra slips.

## Design decisions needing the owner

Each item is a choice that changes the acceptance criteria above. Recommendations match the criteria as written.

### D1. Where the local profile stores metadata

- **Option A.** SQLite file (proposal: `./data/cited_rag.db`) through SQLAlchemy and `aiosqlite`. Postgres stays the production system of record (ADR-002).
- **Option B.** In-memory repositories. Data is gone when the process exits.
- **Option C.** Postgres stays required. Only Redis and Qdrant become optional. This matches the smallest note in R3-01 and still blocks a student who cannot install Postgres.

**Recommendation:** A. The current migrations cannot be switched with a URL. `0001_core_metadata.py` uses `postgresql.UUID`, `JSONB`, and a partial unique index, and later revisions add more `JSONB`. Do that work in a new ADR that says SQLite is a learning profile: fewer constraints, one writer, not the production store. Option B is acceptable for rank 2 only. Option C leaves the HTTP demo blocked on this class of machine.

### D2. How local ingestion runs

- **Option A.** The API lifespan starts a task that drains `MemoryJobQueue` and calls `process_ingestion_job`. The client still sees `202 QUEUED` and then `READY`.
- **Option B.** The upload handler runs the job before it returns, and the response is already `READY`.
- **Option C.** A documented debug endpoint or a second command runs one job.

**Recommendation:** A. The curriculum’s point (ADR-007) is that ingestion is asynchronous. Tests should be able to pump the queue without sleeping on a timer. Production and `development` keep Redis and arq.

### D3. In-memory Qdrant versus the test double

- **Option A.** `AsyncQdrantClient(location=":memory:")` when `CITED_RAG_QDRANT_URL` is unset on the local profile. A real URL still uses `url=`.
- **Option B.** `MemoryRetrievalStore` for the local profile.

**Recommendation:** A for the HTTP profile, so students exercise named vectors and payload filters in `QdrantRetrievalStore`. Pass `location=`, never `url=":memory:"`. Option B is the right store for the CLI (rank 2), which should not need the Qdrant client’s process-lifetime state. Say so in the CLI module docstring.

### D4. Shape of the CLI

- **Option A.** `python -m cited_rag.demo` prints the handbook questions and exits.
- **Option B.** An interactive REPL.
- **Option C.** Only add cases to `python -m cited_rag.evaluation`.

**Recommendation:** A. The evaluation command scores a frozen file. The demo command shows one PDF a student can open. Pin the remote-work question to the heuristic that is on the branch: page 2 on current `main`, abstain if #64 has merged, unless the sample question or the page text is edited in that same change. Do not start uvicorn.

### D5. How local secrets are created

- **Option A.** Compose refuses to start when the API key, Postgres password, or Qdrant key is missing or is `replace-me` / `cited_rag`.
- **Option B.** `scripts/init-local-env.py` writes a gitignored `.env` with random secrets and prints the API key once. Compose has no default for those values, so a missing file fails fast.
- **Option C.** Keep `replace-me` and `cited_rag` in the teaching demo, and only bind ports to `127.0.0.1`.

**Recommendation:** B, plus the loopback binds. A student can still paste a key. The key is not a string that is in the git history. Generated keys are at least 32 characters so they also satisfy #55 if someone later sets `CITED_RAG_ENVIRONMENT=production`. Set `CITED_RAG_CORS_ALLOW_ORIGINS=http://localhost:8080` in that generated file. Leave the code default alone until that file exists, so an old `.env` does not suddenly fail the console. The Postgres *user* may stay `cited_rag`. The password may not. #66’s init SQL must keep matching the user.

### D6. Redis authentication

- **Option A.** Compose always sets `requirepass` from the password inside `CITED_RAG_REDIS_URL`.
- **Option B.** Password is optional. An empty password means the current no-`AUTH` Redis.
- **Option C.** Do not add a password. Loopback from #57 is enough.

**Recommendation:** A on the Docker path, with the password coming from D5. Rank 1 does not run Redis, so it has nothing to authenticate. Do not commit a placeholder that Compose will actually use. The healthcheck should use the password. Document that it is visible in the container’s process list. That is acceptable for this local file and is worth one sentence in the README so students are not surprised.

### D7. What the rate limit and the quota count

- **Option A.** Per API key: token bucket on document upload and on query, `429` with `Retry-After`. A separate cap on stored bytes per collection, `413` when the next file would exceed it.
- **Option B.** Per client IP.
- **Option C.** One global counter in the process.

**Recommendation:** A. The existing semaphore stays as a concurrency cap. Do not use the client IP. It is wrong behind a proxy and it is the same for every browser on one laptop. Starting defaults: 30 uploads per minute, 60 queries per minute, 200 MiB stored per collection, all settings. Deletion releases bytes. State in the README that two API processes do not share the buckets.

### D8. Tenancy

- **Option A.** Document the current behaviour. One API key, one principal (`uuid5` of `v1-api-key-principal`), every holder sees every collection.
- **Option B.** Map each bearer to a principal id (a hash or a key row) and keep the existing 404 when `owner_id` does not match.

**Recommendation:** A for this teaching repo. The auth story students read is one bearer. Option B is the right follow-up when two people share a deployment. If B is chosen, store a hash, add the two-key test in rank 10, and do not put the raw key in logs.

### D9. Provider URL policy

- **Option A.** Allow only `https` hosts that are not loopback, link-local, or private. Follow no redirects.
- **Option B.** Option A, plus `CITED_RAG_ALLOW_LOCAL_PROVIDERS=1` to permit `http://127.0.0.1` (and other loopback) for a local model. Production rejects the flag. Follow no redirects to a different host.
- **Option C.** Ship #56 only.

**Recommendation:** B. Students run Ollama-class servers on loopback. A hosted key must not be sendable to a link-local address or to a URL that redirects at a second server whose body we would parse. Apply the helper to generation, Jev, and the Qdrant `/ready` probe. The probe continues to send no bearer.

### D10. PDF budget settings

- **Option A.** `CITED_RAG_MAX_PDF_PAGES` (default 100) and `CITED_RAG_MAX_EXTRACTED_CHARS` (default 200000), with a hard ceiling the settings object rejects.
- **Option B.** Per-collection columns.
- **Option C.** Leave the #63 constants.

**Recommendation:** A. Ceiling proposal: 2,000 pages and 2,000,000 characters. The cap counts raw extracted text, which is what #63 counts. A per-collection override can wait. The chat console may gain one sentence for `PDF_TOO_LARGE`. That copy is optional and small.

### D11. When a paraphrase is allowed to be `ANSWERED`

- **Option A.** Keep the #64 rule as the only policy. Every content word of the claim is on the cited page. Hosted paraphrases fail the request.
- **Option B.** Add a second policy, off by default, that requires a minimum fraction of the claim’s content tokens to appear in the cited text, and that still rejects zero overlap.
- **Option C.** Add an entailment model.

**Recommendation:** B as a setting, default remaining A until rank 4 shows the false-answer rate for B. Do not add an entailment model in this cut. The heuristic keeps copying page text, so the sample handbook stays stable under A.

### D12. How the golden file grows

- **Option A.** Replace `evaluation/golden/v1.json` and update the README table.
- **Option B.** Add `evaluation/golden/v2.json`. Leave v1 and the README table frozen until you accept a new report.
- **Option C.** Generate cases from `samples/acme-hr-policy.pdf` at evaluation time.

**Recommendation:** B. v1 is the published baseline. v2 should carry at least 12 hand-checked cases with the tags in rank 4. Split `citation_correctness` from `citation_validity` in the report, which is what ADR-010 describes and what #60 folded into one field on purpose. Keep nDCG, and label it as binary until someone adds graded labels.

### D13. OCR

- **Option A.** An optional extra (`cited-rag[ocr]`, or the existing Docling extra with an explicit backend name). The default install does not download weights.
- **Option B.** OCR on for every PDF.
- **Option C.** No OCR. Only a clearer `PDF_UNSUPPORTED` message.

**Recommendation:** A, and do the message from C in that same change so the default path explains itself. Page provenance stays mandatory. A failed OCR page is a permanent error, not an empty chunk. Rank 11’s budgets are the #63 caps.

### D14. How a student turns the local profile on

- **Option A.** `CITED_RAG_ENVIRONMENT=local` opts in. `development` with a missing URL still fails.
- **Option B.** Any `development` process with a missing Redis or Qdrant URL silently uses in-memory adapters.

**Recommendation:** A. Silent fallback hides a Compose hostname typo and then serves an empty in-memory index. The `.env.example` comment and the README “no Docker” section should show the one variable that selects the profile.

## What this pull request does

none of these are implemented in this PR. The open fix PRs #53–#67 stay the place where current defects are repaired. This file is the backlog and the decision list for the work those PRs do not contain.
