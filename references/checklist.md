# Requirement Completeness Audit Checklist

Use this checklist during Steps 1–5 of the audit to catch common cross-module, schema, and lifecycle blind spots.

---

## Step 1: Vertical Traceability
- **UI ↔ Backend**:
  - Do UI filters, pagination parameters, sort orders, and multi-select arrays bind cleanly to backend request VOs?
  - Are all status enums (including newly split statuses like `in_progress` vs `failed`) handled in UI badges, polling stop-conditions, and retry buttons?
- **Controller ↔ Domain ↔ DB**:
  - Are request validation annotations aligned with PRD limits (max lengths, numeric min/max, enum values)?
  - Do optimistic lock / CAS updates (`WHERE version = ?` or `WHERE status IN (...)`) happen **before** child table writes and return explicit conflict errors when affected rows != 1?
  - Does cascading delete or re-ordering clean up all child records, pending external jobs, and avoid unique-key swap collisions?
- **DDL & Migration**:
  - Do `NOT NULL` columns have safe defaults or guaranteed non-null writes?
  - Are payload storage columns wide enough (`JSON` / `MEDIUMTEXT` instead of 64KB `TEXT` for large AI/document payloads)?
  - Does migration backfill align with effective-status derivation logic (e.g., legacy rows with `start_time IS NULL` and `end_time = '2099-12-31'`)?

---

## Step 2: Cross-Module Producer-Consumer Closure
- **Inter-Module Seams via DB / Cache / MQ**:
  - Trace what Module A actually serializes into `job_record.request_payload` (or cache/outbox) vs what Module B's parser actually reads (e.g., top-level camelCase `orderCode` vs nested snake_case `order_code`).
  - Confirm single-item vs multi-region/batch structures handle `N > 1` items by explicit primary key (`itemId` / `regionId`) rather than picking `.get(0)`.
  - Never treat downstream unit tests that hardcode synthetic JSON strings as proof of integration.
- **Transaction & Lifecycle Safety**:
  - Trigger external HTTP/MQ calls inside `TransactionSynchronization.afterCommit()` (with direct invocation fallback when no transaction is active) so callbacks never race uncommitted DB rows (`NOT_FOUND`).
  - Wrap `afterCommit` failures in independent error-handling that transitions both the outbound record and the parent business state to `FAILED` (avoiding permanent `PROCESSING` / `PENDING` deadlocks).
  - Verify terminal callback consumers persist raw `data` verbatim for audit/troubleshooting and guard against duplicate or superseded callbacks.

---

## Step 3: Bidirectional Schema Diff & Common Traps
Run `./scripts/extract_contract_fields.py` on both sides and check every endpoint for:

1. **Jackson / Snake-Case Drift**:
   - Java field `taskType` without `@JsonProperty("task_type")` silently receives `null` when peer sends `"task_type"`.
   - When evolving keys (e.g., `legacy_code` -> `externalCode`), either update both sides together or support `@JsonAlias` / multi-key fallback on the reader.
2. **Pydantic Strictness Traps**:
   - `extra="forbid"`: Any unrequested debug/snapshot field sent by client causes HTTP 422.
   - `min_length=1` on `str | None`: Sending empty string `""` fails validation even when `None`/`null` is allowed—always normalize strings with `trimToNull` on export.
   - `strict=True` on `int` / `bool`: Passing numeric strings `"1"` or string booleans `"true"` fails validation.
   - Nested array/enum constraints (e.g., equal-length parallel arrays `codes[]`/`names[]`, deduplicated items, monotonic 1-based sequence numbers `1..N`, normalized unit bounds `x+w <= 1, y+h <= 1`).
3. **Resilience & Cleanup**:
   - Missing `@JsonIgnoreProperties(ignoreUnknown = true)` on Java response/callback DTOs causes failures whenever peers add observability or review fields (e.g., `review_notes`, `region_label`, `duration_ms`, `failure_stage`).
   - Identify dead DTO fields no longer emitted by the peer and unused by business logic.
4. **64-bit ID Precision**:
   - Snowflake/64-bit `Long` IDs exceeding $2^{53}-1$ must remain strings in JS/JSON where consumed by browsers or strict ID parsers.

---

## Step 4: Horizontal Consistency Grid
Build a comparison table for every concept shared across multiple endpoints:
- **Code/Name Catalogs**: Do read APIs, candidate APIs, job snapshots, and proxy endpoints all resolve category/attribute codes via one shared catalog helper (instead of diverging DB column values vs master data codes, or falling back to parent codes)?
- **Null/Zero Semantics**: Does `0` mean "unset -> export `null`" consistently across Endpoint A, Endpoint B, and Endpoint C (or is one endpoint still leaking raw `0`)?
- **Ordering & Deduplication**: Are container/area/item lists sorted deterministically with identical tie-breakers (e.g., `(sort_order, id)`)?
- **Date/Time & URL Validation**: Are timestamps consistently formatted, and are asset URLs validated cleanly (HTTP/HTTPS, non-empty host, expected path type)?

---

## Step 5: Release Coupling & Rollout Safety
- Check whether any verified finding requires synchronized deployment between services (e.g., Service A removes legacy field `X` in favor of `Y`, while Service B still requires `X`).
- Document explicit deployment ordering (`Peer deploys first` / `Coordinated release`) and rollback safety.
