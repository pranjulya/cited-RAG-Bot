# Architectural Decisions & Rationale Index

Decisions here are binding constraints. Create a full ADR only for a hard-to-reverse, surprising decision with a material trade-off.

## Decision Index

| Decision | Status | Rationale / Context | Consequence / Trade-off |
|---|---|---|---|
| Evidence-bound generation | Accepted | Invented citations must fail rather than degrade silently. | Unsupported questions return an explicit insufficient-evidence outcome. |
| Provider adapters | Accepted | Keep hosted model SDKs outside domain logic. | Core behavior remains testable without network calls. |
| PostgreSQL-backed state | Accepted | Preserve durable provenance and lifecycle state. | Schema changes require migrations. |
