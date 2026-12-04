# requirement-completeness-audit

An AI coding agent skill for auditing **end-to-end requirement completeness**, **pre-release readiness**, and **bidirectional cross-service / frontend-backend API contract alignment** across code, schemas, and DDL.

> 面向 AI 编程助手的全链路需求完成度与联调契约审计 Skill —— 专治“单个模块和假单测全绿，跨服务一联调就断”。

---

## Why This Skill Exists / 解决什么痛点

In multi-service and full-stack projects, missing requirements rarely fail loudly inside a single unit test. Most production/integration bugs happen in the seams:
1. **Producer–Consumer Drift**: Upstream writes one JSON shape into a job table / MQ topic / cache, while downstream tests pass against handwritten mock JSON that upstream never produces.
2. **Silent Serialization Mismatches**: Missing `@JsonProperty("snake_case")` turns fields into `null`, or missing `ignoreUnknown = true` breaks deserialization when peers add metadata fields.
3. **Asymmetric Validation**: An endpoint emits empty string `""` or raw `0` while a strict peer schema (`min_length=1`, `extra="forbid"`, `Literal[1,2,3] | None`) rejects it.
4. **Horizontal Divergence**: Endpoint A normalizes a shared field or status (`0` -> `null`), while sibling Endpoint B inside the same service forgets to do so.

---

## 6-Step Audit Workflow / 六步全链路核查法

| Step | Focus | Key Output |
|---|---|---|
| **0. Scope & Source of Truth** | Inventory all repos, branches, PRDs/specs, and authoritative peer schemas | Explicit audit boundary |
| **1. Vertical Traceability** | Trace `UI -> Controller -> Domain -> SQL -> DDL` (happy/fail/empty/idempotency/locks) | PRD & AC coverage gaps |
| **2. Producer–Consumer Closure** | Inspect actual upstream serializers vs actual downstream parsers (`afterCommit`, failure fallback) | Seam disconnects & deadlock risks |
| **3. Bidirectional Schema Diff** | Extract wire fields from Java / Python / TypeScript and diff both directions | Required/missing/dead/strictness mismatches |
| **4. Horizontal Consistency Grid** | Compare shared concepts (codes, `0` vs `null`, sorting, timestamps, URL checks) across all APIs | Cross-endpoint inconsistency |
| **5. Empirical Checks & Release Coupling** | Run builds/tests/read-only probes and map version-skew rollout dependencies | Verification evidence & deploy ordering |
| **6. Ranked Report (Read-Only)** | Present `P0 / P1 / P2 / Release Coupling / Deferred` findings with exact `file:line` citations | Actionable sign-off checklist |

---

## Directory Layout / 目录结构

```text
requirement-completeness-audit/
├── SKILL.md                         # Core trigger, 5 iron rules & 6-step workflow
├── README.md                        # Documentation
├── LICENSE                          # MIT License
├── references/
│   ├── checklist.md                 # Fine-grained checks & common trap library
│   └── report-template.md           # Standardized P0/P1/P2 audit report template
└── scripts/
    └── extract_contract_fields.py   # Zero-dependency wire field extractor (Java / Python / TS)
```

---

## Installation / 安装方式

### Global (All Projects) / 全局安装
Copy the skill folder to your global agent skills directory:

```bash
cp -r requirement-completeness-audit ~/.gemini/config/skills/requirement-completeness-audit
```

### Project-Local / 项目级安装
Or place it inside a repository's `.agents/skills/` folder to share with your team via Git:

```bash
mkdir -p .agents/skills
cp -r requirement-completeness-audit .agents/skills/requirement-completeness-audit
```

---

## Helper Script Usage / 契约字段提取脚本用法

`scripts/extract_contract_fields.py` uses only the Python 3 standard library (no third-party dependencies):

```bash
python3 scripts/extract_contract_fields.py \
  --java path/to/backend/src/dto path/to/backend/src/vo \
  --python path/to/peer-service/src/schemas path/to/peer-service/src/adapters \
  --ts path/to/frontend/src/types \
  --format markdown
```

Use `--format json` for machine-readable output.

---

## License

[MIT](./LICENSE)
