---
name: requirement-completeness-audit
description: >-
  Audit end-to-end requirement completeness, pre-release readiness, and bidirectional
  cross-service or frontend-backend API contract alignment across code, schemas, and DDL.
  Use when the user asks to evaluate requirement completion, check PRD/spec coverage,
  verify cross-repo integration readiness, or diff HTTP/MQ contracts before release.
---

# Requirement Completeness Audit

Systematically verify whether a requirement is truly complete end-to-end—not just in isolated unit tests or a single spec—by tracing from PRDs/specs through frontend UI, backend handlers, database transactions, DDL migrations, and bidirectional cross-service contracts.

## Iron Rules

1. **Read-Only During Audit**: Produce a severity-ranked findings report first and wait for user confirmation before editing any code or migrations.
2. **Source-of-Truth Priority**:
   - **PRDs & Acceptance Criteria** > **Actual Peer Code** (Pydantic/OpenAPI/Protobuf schemas, controllers, routers) > **API Docs** (which drift behind code) > **Live/Target DDL**.
3. **Never Trust Handwritten Test JSON**: When Module A writes a payload (e.g., to an async job table, JSON column, MQ topic, or cache) and Module B reads it, inspect **Module A's actual serializer** and **Module B's actual parser** together. Downstream tests often pass with mocked JSON that the real upstream never emits.
4. **Trace Shared Concepts Horizontally**: Whenever a business concept appears in multiple endpoints (e.g., enum `0` vs `null`, camelCase vs snake_case keys, brand/category code normalization, date formats), inspect **every** producer and consumer in the codebase—never fix or check only one endpoint.
5. **Evidence-Only Reporting**: Every finding must cite exact file paths, symbol names, and line numbers observed in tool output. Mark inferences explicitly.

## 6-Step Audit Workflow

### Step 0: Scope, Repositories & Source-of-Truth Inventory
- List all participating repositories (backend, peer/AI/worker services, frontend, SQL migrations) and record their current branches / `HEAD` commits.
- Explicitly note out-of-scope or recently merged external modules so boundaries are transparent.
- Establish the authoritative contract files for every integration boundary.

### Step 1: Vertical Requirement & AC Traceability
- Map every PRD requirement and Acceptance Criterion (AC) through the full vertical slice:
  `UI / Client Call -> Controller / Validation -> Manager / Domain -> SQL / Mapper -> DDL / Indexes`.
- Check happy path, empty states, failure states, idempotency/retries, concurrency/optimistic locks, and legacy/existing data compatibility.
- Verify migration SQL matches query predicates and column constraints (e.g., nullability, column length, JSON vs TEXT limits, virtual columns).
- Consult [checklist.md](./references/checklist.md#step-1-vertical-traceability) for detailed checks.

### Step 2: Cross-Module Producer-Consumer Closure
- Inventory every seam where data crosses module boundaries via persistence or messaging:
  - Async job/outbox tables (e.g., `job_record.request_payload` / `response_payload`)
  - JSON columns, caches (Redis), and MQ/Kafka events
- Verify three properties on every seam:
  1. **Real serialization match**: Upstream writer DTO matches downstream reader DTO/Map keys.
  2. **Transaction boundary**: Outbound HTTP/MQ calls run in `afterCommit` (preventing `NOT_FOUND` race conditions) with failure fallback that marks records `FAILED` so tasks never hang in `PENDING`.
  3. **Idempotency & superseded-callback guards**: Late/duplicate callbacks cannot overwrite newer state.

### Step 3: Bidirectional Field-by-Field Schema Diff
- Run [extract_contract_fields.py](./scripts/extract_contract_fields.py) on Java DTO/VO, Python Pydantic, and TypeScript contract files to extract true wire field names and strictness settings.
- Perform a **bidirectional diff** for every HTTP, MQ, and proxy endpoint:
  1. **Receiver strict checks vs. Sender guarantees**: Missing required fields, empty string `""` violating `min_length=1`, `extra="forbid"` rejecting extra fields, enum mismatches, 64-bit `Long` precision loss in JS.
  2. **Sender emits vs. Receiver reads**: New fields added by sender but ignored or missing `@JsonProperty` / `@JsonAlias` on receiver (silently deserializing as `null`).
  3. **Dead fields & tolerance**: Deprecated fields lingering in DTOs and missing `@JsonIgnoreProperties(ignoreUnknown = true)`.

### Step 4: Horizontal Consistency Grid for Shared Concepts
- Extract concepts shared across multiple APIs or layers (IDs, status codes, enums where `0` vs `null` matters, code/name catalog mappings, coordinate systems, ordering rules, timestamp formats).
- Build a side-by-side comparison grid covering every producer/consumer across the codebase. Flag any divergence where one endpoint normalizes or filters differently from its siblings.

### Step 5: Empirical Checks & Release Coupling
- Run non-destructive verification where available: compilation, unit tests, static SQL syntax/EXPLAIN review, or read-only DB queries.
- Identify **cross-repo release coupling**: Breaking changes where Deploying Service A before Service B would fail integration (e.g., newly introduced required keys or renamed proxy fields).

### Step 6: Deliver the Ranked Audit Report
- Present findings using [report-template.md](./references/report-template.md), classified into:
  - **P0 (Blocker)**: Broken main flow, data corruption, deadlock/hanging state, runtime serialization crash.
  - **P1 (Functional Defect)**: Silent logic bypass, boundary validation failure (`min_length=1`), missing mapping, broken edge cases.
  - **P2 (Hardening & Hygiene)**: Missing `ignoreUnknown`, dead DTO fields, stale comments, optional enhancement gaps.
  - **Release Coupling**: Ordered rollout dependencies across teams/services.
  - **Deliberately Deferred**: Fields already preserved in raw audit logs/tables that lack UI/business consumers.
- End by asking the user which items should be implemented now.

## Supporting Resources
- Detailed verification checklist & common blind-spot patterns: [checklist.md](./references/checklist.md)
- Output report template: [report-template.md](./references/report-template.md)
- Wire-field extractor script (Java / Python Pydantic / TypeScript): [extract_contract_fields.py](./scripts/extract_contract_fields.py)
