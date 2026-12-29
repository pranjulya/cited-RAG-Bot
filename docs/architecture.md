# Architecture

> Verified against `3d8ef27` (2026-10-14). Update in the same commit as any flow, state, or invariant change.

## 1. Shape

FastAPI RAG service and web console for PDF question answering with page-level evidence citations.

## 2. Component Map

| Component | Responsibility |
|---|---|
| `src/` | Source area; see `AGENTS.md` for literal files |
| `web/src/` | Source area; see `AGENTS.md` for literal files |
| `scripts/` | Source area; see `AGENTS.md` for literal files |

Detailed project design remains in the existing HLD, LLD, ADR, operations, and evaluation documents. This file is the short routing map, not a duplicate specification.

## 3. Invariants

| ID | Invariant | Enforced in |
|---|---|---|
| I1 | Answers cite only evidence supplied to generation as E1..En. | Source and tests mapped in `AGENTS.md` |
| I2 | Every retrieval and mutation remains collection-scoped. | Source and tests mapped in `AGENTS.md` |
| I3 | Document, version, page, and chunk provenance survives ingestion through answer rendering. | Source and tests mapped in `AGENTS.md` |

## 4. State & Persistence Models

See the mapped source modules and existing detailed design documents for schemas, stores, and lifecycle state.

## 5. Error Map

| Failure Case | Internal Handling | Client/Operator Result |
|---|---|---|
| Invalid or untrusted input | Validate at the boundary before state mutation | Typed rejection without internal detail |
| Required dependency unavailable | Preserve durable state and fail explicitly | Retryable/unavailable outcome; never fabricated success |
| Invariant violation | Stop the transition and retain evidence | Deterministic failure visible to tests and operators |
