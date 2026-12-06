# HSK Master WebApp — ADLC Evaluation Benchmark Product

Full-stack **HSK 1–6 Chinese Learning & Mock Exam Platform** (FastAPI + Dual-Backend SQLite WAL / PostgreSQL 16 + Alembic 2-Way Migrations + Vanilla JS/HTML + pytest) maintained as the live benchmark product for measuring architectural, governance, and quality improvements across **ADLC (`nkokkoyit/adlc-2.1`)** iterations.

## ADLC Benchmark Evolution Ledger

Track every ADLC upgrade by comparing Git tags (`git diff <old-tag>..<new-tag> --stat`) and GitHub Actions CI runs:

| Release Tag | ADLC Version | Capabilities Added | REST APIs | Automated Tests | Ruff / Bandit | Governance & Verification Gates |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| `v1.0.0-adlc-2.0-mvp` | **ADLC 2.0** | 6-screen MVP, HSK 1–6 curriculum (60 vocab, 12 grammar, 30 quizzes), SM-2 SRS, Pinyin NFC, NĐ 13/2023 PII masking | 19 | 23 / 23 PASS | 0 / N/A | Initial baseline (2-Gate CI) |
| `v1.1.0-adlc-2.1.1-pilot` | **ADLC 2.1.1** | Timed Mock Exam Engine (300-pt scale), Move-37 idempotent checkpoint, anti-cheat deadline, zero-IDOR, 0-token curriculum validator | 23 (+4) | 29 / 29 PASS | 0 / N/A | 60/60 vocab, 30/30 quiz *(4 routes drifted from UI/OpenAPI)* |
| `v1.2.0-adlc-2.2-prod` | **ADLC 2.2.1** | Full-stack Tab 6 Mock Exam + Validator UI sync, `POST /api/auth/logout-all`, sliding-window Rate Limit (`429 Retry-After`), 24h Session TTL (`SESSION_EXPIRED`), HSTS/Permissions-Policy, Bandit SAST + 0-Token Contract-UI Parity CI Gate | 24 (+1) | 34 / 34 PASS | 0 / 0 High-Med | **5-Gate Prod CI** (`24/24` routes synced, `0` XSS sinks, `0` LLM tokens) |
| `v1.3.0-adlc-2.2-pg-alembic` | **ADLC 2.2.1 (Tier 3 HITL)** | Move-37 **Dual-Backend Adapter** (SQLite WAL fallback + **PostgreSQL 16** via `HSK_DATABASE_URL`), **Alembic 2-way migrations** (`upgrade head` ↔ `downgrade base` across all 8 tables & 7 indexes), atomic NĐ 13 erasure covering `exam_sessions`, `db_backend` health observability, hardened `docker-compose.yml` with `postgres:16-alpine` | 24 | 37 / 37 PASS *(SQLite + Live PG 16)* | 0 / 0 High-Med | **Tier 3 HITL Signed (`human_admin`, RBAC `403`, Anti-TOCTOU `409`) + 6-Gate Postgres 16 CI** |
| `v1.4.0-adlc-2.2-po-complete` | **ADLC 2.2.1 (Live Docker Cluster + PO Loop)** | PO audit fixed **2 P0 Tab 6 browser runtime bugs** (undefined `clearEl` + CSP-blocked `onclick:`), hardened `el()` CSP guard, added `GET /api/exam/history` + Tab 6 History UI, 1-click weak-vocab → SM-2 SRS remediation (Hanzi/Pinyin), NĐ 13 `exam_history` export, and 0-token JS DOM/CSP CI gate | 25 (+1) | 40 / 40 PASS *(SQLite + Live PG 16)* | 0 / 0 High-Med | **Live Cluster Closed-Loop (`REJECT -> Auto-Gotcha` + `APPROVE`), Verifier `:ro` Sandbox, `25/25` Parity + 0 JS CSP violations** |

> **Compare ADLC 2.0 → ADLC 2.1.1:** `https://github.com/nkokkoyit/hsk-master-webapp/compare/v1.0.0-adlc-2.0-mvp...v1.1.0-adlc-2.1.1-pilot`  
> **Compare ADLC 2.1.1 → ADLC 2.2.1 (v1.2):** `https://github.com/nkokkoyit/hsk-master-webapp/compare/v1.1.0-adlc-2.1.1-pilot...v1.2.0-adlc-2.2-prod`  
> **Compare v1.2 → v1.3 (Tier 3 HITL PostgreSQL 16 + Alembic):** `https://github.com/nkokkoyit/hsk-master-webapp/compare/v1.2.0-adlc-2.2-prod...v1.3.0-adlc-2.2-pg-alembic`  
> **Compare v1.3 → v1.4 (Live ADLC 2.2.1 Cluster + PO Completion):** `https://github.com/nkokkoyit/hsk-master-webapp/compare/v1.3.0-adlc-2.2-pg-alembic...v1.4.0-adlc-2.2-po-complete`

## Repository Layout

```text
.
├── .github/workflows/ci.yml        # 6-Gate Prod CI: Ruff + Bandit + Curriculum + Contract Parity + PG16 Alembic + Dual-Backend Pytest
├── alembic.ini                     # Alembic Dual-Backend config (HSK_DATABASE_URL / HSK_DB_PATH)
├── alembic/
│   ├── env.py                      # Dynamic SQLite + PostgreSQL 16 migration runner
│   └── versions/
│       └── 0001_initial_hsk_schema.py # 2-way upgrade/downgrade for all 8 tables & 7 indexes
├── docs/openapi_contract.md        # REST API contract specification (24 endpoints)
├── scripts/
│   └── check_contract_parity.py    # 0-token Backend/OpenAPI/Frontend parity & zero-XSS gate
├── src/
│   ├── server/
│   │   ├── main.py                 # FastAPI app (24 REST endpoints + security middleware)
│   │   ├── db_adapter.py           # Dual-Backend SQLite WAL + PostgreSQL 16 pooled adapter
│   │   ├── db.py                   # 8-table persistence layer (portable ON CONFLICT & NĐ 13 erasure)
│   │   ├── exam_engine.py          # Mock Exam Engine (Dual-Backend) + 0-Token Content Validator
│   │   ├── hsk_core.py             # Pinyin tone-mark NFC converter & SM-2 SRS engine
│   │   ├── curriculum_data.py      # HSK 1-6 dataset (60 vocab, 12 grammar, 30 quizzes)
│   │   └── security.py             # XSS sanitization, PII masking, rate limiter & scrypt auth
│   └── web/                        # Zero-framework frontend (index.html, app.js, styles.css)
├── tests/
│   ├── test_hsk_acceptance.py      # 23 core acceptance, SRS, Pinyin & NĐ 13 tests
│   ├── test_hsk_exam_pilot.py      # 6 Mock Exam Engine, Move-37, IDOR & anti-cheat tests
│   ├── test_hsk_v12_prod_hardening.py # 5 Rate-limit, Session TTL, logout-all & parity tests
│   └── test_hsk_v13_pg_alembic.py  # 3 Dual-Backend SQLite + Live PostgreSQL 16 & Alembic 2-way tests
├── docker-compose.yml              # Hardened postgres:16-alpine + Alembic migrate + FastAPI app
├── Dockerfile
└── requirements.txt
```

## Quick Start & Local Verification

### Mode 1: Zero-Friction SQLite (Default)
```bash
pip install -r requirements.txt pytest httpx ruff bandit

# 1. Run Alembic migrations on SQLite
alembic upgrade head

# 2. Run Gates 1-4 & SQLite tests
ruff check src tests scripts alembic
bandit -r src alembic -ll
python3 scripts/check_contract_parity.py
pytest -v

# 3. Start local server
uvicorn src.server.main:app --host 127.0.0.1 --port 8090
```

### Mode 2: Production PostgreSQL 16 + Alembic 2-Way Migrations
```bash
export HSK_DATABASE_URL="postgresql://hsk_app:hsk_local_dev_change_me@127.0.0.1:5432/hsk_master"
export HSK_AUTO_INIT_SCHEMA=0

# Apply & verify 2-way Alembic migrations
alembic upgrade head
alembic current

# Run full test suite against BOTH SQLite and live PostgreSQL 16
HSK_TEST_PG_URL="$HSK_DATABASE_URL" pytest -v

# Or launch full hardened stack via Docker Compose
docker compose up --build
```
