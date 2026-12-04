# Requirement Completeness Audit Report Template

Use this structure when delivering Step 6 findings (keep audit strictly read-only until the user confirms which items to fix).

```markdown
## Audit Summary: <Requirement / Release Name>

### 1. Audit Scope & Source of Truth
- **Repositories & Commits**:
  - Primary Service: `<repo>` (`<branch> @ <commit>`)
  - Peer Service: `<repo>` (`<branch> @ <commit>`)
  - Frontend / DDL: `<repo>` (`<branch> @ <commit>`)
- **Authoritative Sources**: <PRD / Spec files, Peer schemas/routers, Target DDL>
- **Out of Scope**: <Explicitly excluded modules, if any>

---

### 2. Overview Tables

#### A. Functional / PRD Coverage
| Req / AC ID | Feature Area | Status | Notes |
|---|---|---|---|
| AC-001 | ... | Covered / Gap | ... |

#### B. Cross-Service Contract Alignment
| # | Endpoint / Topic | Direction | Status | Key Findings |
|---|---|---|---|---|
| 1 | `POST /v1/...` | Sender -> Receiver | Aligned / P0 / P1 / P2 | ... |

---

### 3. Detailed Findings

#### [P0] Blockers (Must Fix Before Merge/Release)
1. **<Short Title>**
   - **Location**: `<file_path>#L<start>-L<end>` ↔ `<peer_file_path>#L<start>-L<end>`
   - **Observed Fact**: <What the upstream code emits vs what downstream parses/validates>
   - **Impact / Trigger**: <Exact failure mode, runtime exception, or silent data loss>
   - **Recommended Fix**: <Minimal safe change>

#### [P1] Functional Defects
1. **<Short Title>**
   - **Location**: ...
   - **Observed Fact**: ...
   - **Impact / Trigger**: ...
   - **Recommended Fix**: ...

#### [P2] Hardening & Contract Hygiene
1. **<Short Title>**
   - **Location**: ...
   - **Observed Fact**: ...
   - **Recommended Fix**: ...

---

### 4. Cross-Repo Release Coupling
- **<Interface / Feature>**: <Describe version skew risk and required deployment order between services>.

---

### 5. Deliberately Deferred / Audit-Only Data
- **<Item>**: <e.g., `audit_notes` and `decision_trace[]` are omitted from business tables as there is no UI consumer, while raw payloads remain preserved verbatim in `job_audit_log.raw_payload`>.

---

Which items would you like me to implement first?
```
