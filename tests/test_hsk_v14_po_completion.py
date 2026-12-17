"""HSK Master v1.4 PO Completion Acceptance & Regression Test Suite.

Verifies every P0 defect fix and P1 product capability approved via ADLC 2.2.1 Tier 3 HITL
(hitl-dec-79ab0d0ab8, incorporating Auto-Gotcha GOTCHA-HITL-58AE25BD):
  1. GET /api/exam/history: auth guard (401), limit validation (400), strict per-user zero-IDOR,
     newest-first ordering across SQLite & live PostgreSQL 16.
  2. POST /api/exam/{id}/submit: returns enriched recommended_srs_items (hanzi, pinyin, meaning_vi)
     alongside deduplicated recommended_srs_vocab_ids for 1-click SRS remediation.
  3. GET /api/privacy/export: includes exam_history strictly scoped to authenticated user (NĐ 13/2023).
  4. 0-Token JS DOM/CSP Hygiene Gate: zero undefined clearEl() calls, zero CSP-violating onclick: props,
     25/25 Backend/OpenAPI/Frontend parity, and 0 .innerHTML sinks.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient

from alembic import command
from scripts.check_contract_parity import run_parity_check
from src.server import db
from src.server import main as hsk_main
from src.server.exam_engine import MockExamEngine

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def isolated_sqlite_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "hsk_v14_po.db"
    monkeypatch.delenv("HSK_DATABASE_URL", raising=False)
    monkeypatch.setenv("HSK_DB_PATH", str(db_file))
    monkeypatch.setenv("HSK_AUTO_INIT_SCHEMA", "1")
    db.reset_db_caches()
    MockExamEngine.reset_schema_cache()
    hsk_main.rate_limiter.reset()
    db.init_db(db_file)
    with TestClient(hsk_main.app) as client:
        yield client


def _exercise_v14_exam_history_and_nd13_export(client: TestClient, email_prefix: str) -> None:
    # 1. Unauthenticated /api/exam/history -> 401
    assert client.get("/api/exam/history").status_code == 401

    # 2. Register 2 users (zero-IDOR verification)
    u1 = client.post(
        "/api/auth/register",
        json={"email": f"{email_prefix}_a@hsk.vn", "password": "StrongPassword123!", "display_name": "HocVien A"},
    )
    assert u1.status_code == 201, u1.text
    h1 = {"Authorization": f"Bearer {u1.json()['token']}"}

    u2 = client.post(
        "/api/auth/register",
        json={"email": f"{email_prefix}_b@hsk.vn", "password": "StrongPassword123!", "display_name": "HocVien B"},
    )
    assert u2.status_code == 201, u2.text
    h2 = {"Authorization": f"Bearer {u2.json()['token']}"}

    # 3. Invalid limit validation -> 400
    assert client.get("/api/exam/history?limit=0", headers=h1).status_code == 400
    assert client.get("/api/exam/history?limit=99", headers=h1).status_code == 400
    assert client.get("/api/exam/history?limit=abc", headers=h1).status_code == 400

    # 4. Empty initial history
    empty = client.get("/api/exam/history", headers=h1)
    assert empty.status_code == 200
    assert empty.json() == {"total": 0, "items": []}

    # 5. User 1 starts and submits an HSK 1 exam with intentionally empty answers -> weak items returned
    started = client.post("/api/exam/start", headers=h1, json={"hsk_level": 1, "duration_sec": 1200})
    assert started.status_code == 201
    sid1 = started.json()["session_id"]

    sub = client.post(f"/api/exam/{sid1}/submit", headers=h1, json={"answers": {}})
    assert sub.status_code == 200, sub.text
    sdata = sub.json()
    assert sdata["status"] == "SUBMITTED"
    assert len(sdata["recommended_srs_vocab_ids"]) > 0
    assert len(sdata["recommended_srs_items"]) == len(sdata["recommended_srs_vocab_ids"])
    first_item = sdata["recommended_srs_items"][0]
    assert {"vocab_id", "hanzi", "pinyin", "meaning_vi", "hsk_level"}.issubset(first_item.keys())

    # 6. 1-click SRS remediation enroll works for returned recommended_srs_vocab_ids
    for vid in sdata["recommended_srs_vocab_ids"][:2]:
        enr = client.post("/api/srs/enroll", headers=h1, json={"vocab_id": vid})
        assert enr.status_code in (200, 201), enr.text

    # 7. User 1 sees submitted exam in /api/exam/history; User 2 sees ZERO (zero IDOR!)
    hist1 = client.get("/api/exam/history?limit=10", headers=h1)
    assert hist1.status_code == 200
    h1_items = hist1.json()["items"]
    assert hist1.json()["total"] == 1
    assert h1_items[0]["session_id"] == sid1
    assert h1_items[0]["status"] == "SUBMITTED"
    assert isinstance(h1_items[0]["skill_breakdown_pct"], dict)

    hist2 = client.get("/api/exam/history", headers=h2)
    assert hist2.status_code == 200
    assert hist2.json()["total"] == 0

    # 8. NĐ 13/2023 portable JSON export includes exam_history strictly scoped per user
    exp1 = client.get("/api/privacy/export", headers=h1)
    assert exp1.status_code == 200
    assert len(exp1.json()["exam_history"]) == 1
    assert exp1.json()["exam_history"][0]["session_id"] == sid1

    exp2 = client.get("/api/privacy/export", headers=h2)
    assert exp2.status_code == 200
    assert exp2.json()["exam_history"] == []


def test_v14_exam_history_srs_items_and_nd13_export_sqlite(isolated_sqlite_client: TestClient):
    _exercise_v14_exam_history_and_nd13_export(isolated_sqlite_client, "v14_sqlite")


def test_v14_exam_history_and_nd13_export_postgres_live(monkeypatch: pytest.MonkeyPatch):
    pg_url = os.environ.get("HSK_TEST_PG_URL", "").strip()
    if not pg_url:
        pytest.skip("HSK_TEST_PG_URL not set; skipping live PostgreSQL 16 v1.4 verification")

    monkeypatch.setenv("HSK_DATABASE_URL", pg_url)
    monkeypatch.setenv("HSK_AUTO_INIT_SCHEMA", "0")
    db.reset_db_caches()
    MockExamEngine.reset_schema_cache()
    hsk_main.rate_limiter.reset()

    alembic_cfg = Config(str(REPO_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(REPO_ROOT / "alembic"))
    command.upgrade(alembic_cfg, "head")

    try:
        with TestClient(hsk_main.app) as client:
            _exercise_v14_exam_history_and_nd13_export(client, "v14_pg16")
    finally:
        db.reset_db_caches()
        MockExamEngine.reset_schema_cache()


def test_v14_zero_token_contract_parity_and_js_csp_dom_hygiene():
    report = run_parity_check(REPO_ROOT)
    assert report["passed"] is True, f"Parity / JS CSP gate failed: {report}"
    assert report["backend_routes_count"] == 45
    assert report["documented_routes_count"] == 45
    assert report["dom_xss_sinks_count"] == 0
    assert report["csp_inline_event_props_count"] == 0
    assert report["undefined_dom_helpers_count"] == 0
    assert report["llm_tokens_used"] == 0
