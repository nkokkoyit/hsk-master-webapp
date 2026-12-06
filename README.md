# HSK Master WebApp — ADLC Evaluation Benchmark Product

Full-stack **HSK 1–6 Chinese Learning & Mock Exam Platform** (FastAPI + SQLite WAL + Vanilla JS/HTML + pytest) maintained as the live benchmark product for measuring architectural and quality improvements across **ADLC (`nkokkoyit/adlc-2.1`)** iterations.

## ADLC Benchmark Evolution Ledger

Track every ADLC upgrade by comparing Git tags (`git diff <old-tag>..<new-tag> --stat`) and GitHub Actions CI runs:

| Release Tag | ADLC Version | Capabilities Added | REST APIs | Automated Tests | Ruff / Bandit | 0-Token Content & Contract-UI Parity |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| `v1.0.0-adlc-2.0-mvp` | **ADLC 2.0** | 6-screen MVP, HSK 1–6 curriculum (60 vocab, 12 grammar, 30 quizzes), SM-2 SRS, Pinyin NFC, NĐ 13/2023 PII masking | 19 | 23 / 23 PASS | 0 / N/A | N/A |
| `v1.1.0-adlc-2.1.1-pilot` | **ADLC 2.1.1** | Timed Mock Exam Engine (300-pt scale), Move-37 idempotent checkpoint, anti-cheat deadline, zero-IDOR, 0-token curriculum validator | 23 (+4) | 29 / 29 PASS | 0 / N/A | 60/60 vocab, 30/30 quiz *(4 routes drifted from UI/OpenAPI)* |
| `v1.2.0-adlc-2.2-prod` | **ADLC 2.2.1** | Full-stack Tab 6 Mock Exam + Validator UI sync, `POST /api/auth/logout-all`, sliding-window Rate Limit (`429 Retry-After`), 24h Session TTL (`SESSION_EXPIRED`), HSTS/Permissions-Policy, Bandit SAST + 0-Token Contract-UI Parity CI Gate | 24 (+1) | 34 / 34 PASS | 0 / 0 High-Med | **100% PASS (`24/24` routes synced, `0` XSS sinks, `0` LLM tokens)** |

> **Compare ADLC 2.0 → ADLC 2.1.1:** `https://github.com/nkokkoyit/hsk-master-webapp/compare/v1.0.0-adlc-2.0-mvp...v1.1.0-adlc-2.1.1-pilot`
> **Compare ADLC 2.1.1 → ADLC 2.2.1:** `https://github.com/nkokkoyit/hsk-master-webapp/compare/v1.1.0-adlc-2.1.1-pilot...v1.2.0-adlc-2.2-prod`

## Repository Layout

```text
.
├── .github/workflows/ci.yml   # Automated CI: ruff + pytest + 0-token curriculum audit
├── docs/openapi_contract.md   # REST API contract specification
├── src/
│   ├── server/
│   │   ├── main.py            # FastAPI app (23 REST endpoints)
│   │   ├── exam_engine.py     # v1.1 Mock Exam Engine + 0-Token Content Validator
│   │   ├── hsk_core.py        # Pinyin tone-mark NFC converter & SM-2 SRS engine
│   │   ├── curriculum_data.py # HSK 1-6 dataset (60 vocab, 12 grammar, 30 quizzes)
│   │   ├── db.py              # SQLite WAL persistence layer
│   │   └── security.py        # XSS sanitization, PII masking & audit logging
│   └── web/                   # Zero-framework frontend (index.html, app.js, styles.css)
├── tests/
│   ├── test_hsk_acceptance.py # 23 core acceptance, SRS, Pinyin & NĐ 13 tests
│   └── test_hsk_exam_pilot.py # 6 Mock Exam Engine, Move-37, IDOR & anti-cheat tests
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

## Quick Start & Local Verification

```bash
pip install -r requirements.txt pytest httpx ruff

# 1. Static lint
ruff check src tests

# 2. 0-Token Curriculum Content Integrity Audit
python3 -c "from src.server.exam_engine import validate_hsk_curriculum_dataset; r = validate_hsk_curriculum_dataset(); print(r); assert r['valid']"

# 3. Full automated test suite (29 tests)
pytest -v

# 4. Run locally
uvicorn src.server.main:app --host 127.0.0.1 --port 8090
```

## Recommended Evaluation Workflow for Future ADLC Upgrades

1. Create a branch from `main` (e.g. `adlc-2.2/feature-x`).
2. Let the upgraded ADLC orchestrator plan, implement, and verify the feature against `hsk-master-webapp`.
3. Open a Pull Request and compare:
   - Diff cleanliness & blast radius (`files changed`, regressions on `test_hsk_acceptance.py`)
   - CI pass rate on first push (`ruff` + `pytest` + 0-token audit)
   - Token consumption & latency logged by ADLC Layer A
4. Tag merged milestones (`v1.2.0-adlc-2.2-...`) and append a row to the **ADLC Benchmark Evolution Ledger** above.
