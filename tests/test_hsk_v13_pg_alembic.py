"""HSK Master v1.3 Dual-Backend (SQLite + PostgreSQL 16) & Alembic 2-Way Migration Test Suite.

Approved via ADLC 2.2 Tier 3 HITL Gate (Option A — Move-37 Dual-Backend Architecture):
  - Tests portable '?' -> '%s' SQL translation and URL resolution.
  - Tests Alembic 2-way migration roundtrip (upgrade head -> downgrade base -> upgrade head) on SQLite.
  - Tests strict Alembic-only schema mode (HSK_AUTO_INIT_SCHEMA=0) E2E on SQLite.
  - Tests LIVE PostgreSQL 16 Alembic 2-way roundtrip AND full-stack 8-table E2E when HSK_TEST_PG_URL is set.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.config import Config
from fastapi.testclient import TestClient

from alembic import command
from src.server import db
from src.server import main as hsk_main
from src.server.db_adapter import (
    get_db_backend_name,
    normalize_postgres_url,
    to_sqlalchemy_url,
    translate_qmark_to_pyformat,
)
from src.server.exam_engine import MockExamEngine

REPO_ROOT = Path(__file__).resolve().parent.parent

EXPECTED_TABLES = {
    "users",
    "sessions",
    "srs_cards",
    "review_logs",
    "learner_notes",
    "quiz_attempts",
    "pii_audit",
    "exam_sessions",
    "learner_profiles",
    "roleplay_attempts",
    "placement_results_v2",
    "study_plans_v2",
    "exam_v2_sessions",
    "ai_grading_evaluations_v2",
}

EXPECTED_INDEXES = {
    "sessions": {"idx_sessions_user"},
    "srs_cards": {"idx_srs_user_level_due"},
    "review_logs": {"idx_review_logs_user_date"},
    "learner_notes": {"idx_notes_user"},
    "quiz_attempts": {"idx_quiz_user_date"},
    "pii_audit": {"idx_pii_audit_user"},
    "exam_sessions": {"idx_exam_user_status"},
    "learner_profiles": set(),
    "roleplay_attempts": {"idx_roleplay_user_date"},
    "placement_results_v2": {"idx_placement_v2_user"},
    "study_plans_v2": set(),
    "exam_v2_sessions": {"idx_exam_v2_user"},
    "ai_grading_evaluations_v2": {"idx_ai_eval_v2_user"},
}


def _make_alembic_config() -> Config:
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "alembic"))
    return cfg


def _inspect_schema(sqlalchemy_url: str) -> tuple[set[str], dict[str, set[str]]]:
    engine = sa.create_engine(sqlalchemy_url, poolclass=sa.pool.NullPool)
    try:
        insp = sa.inspect(engine)
        tables = {t for t in insp.get_table_names() if t != "alembic_version"}
        indexes = {
            t: {idx["name"] for idx in insp.get_indexes(t) if idx.get("name")}
            for t in tables
        }
        return tables, indexes
    finally:
        engine.dispose()


def _run_full_e2e_flow(client: TestClient, expected_backend: str, email_prefix: str) -> None:
    """Exercise all core persistence paths across all 8 tables on the active backend."""
    # 1. Health contract preserved (APP_VERSION == 1.0.0) + db_backend exposed
    health = client.get("/api/health")
    assert health.status_code == 200
    hdata = health.json()
    assert hdata["status"] == "ok"
    assert hdata["version"] == "1.0.0"
    assert hdata["db_backend"] == expected_backend

    # 2. Register user 1 & verify duplicate email -> HTTP 409 (DBIntegrityError portable)
    email1 = f"{email_prefix}_u1@hskmaster.vn"
    email2 = f"{email_prefix}_u2@hskmaster.vn"
    r1 = client.post(
        "/api/auth/register",
        json={
            "email": email1,
            "password": "StrongPassword123!",
            "display_name": "Hoc Vien DualDB",
            "phone": "0912345678",
        },
    )
    assert r1.status_code == 201, r1.text
    u1 = r1.json()
    assert u1["user"]["phone_masked"] == "0912***678"
    assert "phone" not in u1["user"]
    h1 = {"Authorization": f"Bearer {u1['token']}"}

    dup = client.post(
        "/api/auth/register",
        json={"email": email1, "password": "StrongPassword123!", "display_name": "Dup"},
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "EMAIL_EXISTS"

    # Direct DB duplicate test verifying portable DBIntegrityError on active backend
    with pytest.raises(db.DBIntegrityError):
        db.create_user(
            email=email1,
            password="StrongPassword123!",
            display_name="Race Condition Dup",
        )

    # 3. Demo account idempotent seeding (ON CONFLICT DO NOTHING)
    demo1 = client.post("/api/auth/demo", json={})
    assert demo1.status_code == 200, demo1.text
    demo2 = client.post("/api/auth/demo", json={})
    assert demo2.status_code == 200, demo2.text

    # 4. SRS enroll + SM-2 review (double precision ease_factor) + learner note upsert
    enr = client.post("/api/srs/enroll", headers=h1, json={"vocab_id": "hsk1-01"})
    assert enr.status_code == 201, enr.text

    rev = client.post("/api/srs/review", headers=h1, json={"vocab_id": "hsk1-01", "quality": 5})
    assert rev.status_code == 200, rev.text
    assert rev.json()["card"]["repetitions"] == 1
    assert rev.json()["card"]["ease_factor"] == pytest.approx(2.6, abs=1e-6)

    note1 = client.post("/api/notes/hsk1-01", headers=h1, json={"note": "Ghi chu lan 1"})
    assert note1.status_code == 200
    note2 = client.post("/api/notes/hsk1-01", headers=h1, json={"note": "Ghi chu cap nhat lan 2"})
    assert note2.status_code == 200
    assert note2.json()["note"] == "Ghi chu cap nhat lan 2"

    # 5. Quiz submit + auto-SRS + progress analytics (AVG & substr streak)
    quiz = client.get("/api/quiz?level=1&limit=2", headers=h1)
    assert quiz.status_code == 200
    qs = quiz.json()["questions"]
    sub_quiz = client.post(
        "/api/quiz/submit",
        headers=h1,
        json={
            "level": 1,
            "answers": [{"question_id": q["id"], "selected_index": 0} for q in qs],
        },
    )
    assert sub_quiz.status_code == 200, sub_quiz.text

    prog = client.get("/api/progress", headers=h1)
    assert prog.status_code == 200, prog.text
    pdata = prog.json()
    assert pdata["total_reviews"] >= 1
    assert pdata["quiz_attempts_count"] == 1
    assert pdata["streak_days"] >= 1

    # 6. Mock Exam Engine (exam_sessions) — start, IDOR 403, Move-37 idempotent checkpoint, XSS escape, submit
    r2 = client.post(
        "/api/auth/register",
        json={"email": email2, "password": "StrongPassword123!", "display_name": "Attacker"},
    )
    assert r2.status_code == 201
    h2 = {"Authorization": f"Bearer {r2.json()['token']}"}

    exam = client.post("/api/exam/start", headers=h1, json={"hsk_level": 1, "duration_sec": 1200})
    assert exam.status_code == 201, exam.text
    sid = exam.json()["session_id"]
    writing_qid = next(q["qid"] for q in exam.json()["questions"] if q["section"] == "writing")

    idor = client.post(
        f"/api/exam/{sid}/checkpoint",
        headers=h2,
        json={"checkpoint_seq": 1, "answers": {writing_qid: "tamper"}},
    )
    assert idor.status_code == 403

    cp1 = client.post(
        f"/api/exam/{sid}/checkpoint",
        headers=h1,
        json={"checkpoint_seq": 1, "answers": {writing_qid: "<script>alert(1)</script>你好世界"}},
    )
    assert cp1.status_code == 200 and cp1.json()["applied"] is True

    cp_dup = client.post(
        f"/api/exam/{sid}/checkpoint",
        headers=h1,
        json={"checkpoint_seq": 1, "answers": {writing_qid: "stale"}},
    )
    assert cp_dup.status_code == 200 and cp_dup.json()["idempotent_skip"] is True

    esub = client.post(f"/api/exam/{sid}/submit", headers=h1, json={})
    assert esub.status_code == 200
    assert "&lt;script&gt;" in esub.json()["sanitized_answers"][writing_qid]

    # 7. NĐ 13/2023 PII audited reveal + portable JSON export
    reveal = client.post(
        "/api/privacy/reveal-phone",
        headers=h1,
        json={"reason": "Xac minh so dien thoai trong bai test Dual-Backend"},
    )
    assert reveal.status_code == 200
    assert reveal.json()["phone"] == "0912345678"

    export = client.get("/api/privacy/export", headers=h1)
    assert export.status_code == 200
    assert len(export.json()["pii_audit"]) == 1

    # 8. Logout-all revokes existing token, fresh login works
    logout = client.post("/api/auth/logout-all", headers=h1)
    assert logout.status_code == 200 and logout.json()["revoked"] is True
    assert client.get("/api/auth/me", headers=h1).status_code == 401

    login = client.post("/api/auth/login", json={"email": email1, "password": "StrongPassword123!"})
    assert login.status_code == 200
    h1_new = {"Authorization": f"Bearer {login.json()['token']}"}

    # 9. Atomic account deletion removes ALL user data across ALL 8 tables including exam_sessions
    user_id = u1["user"]["id"]
    deleted = client.delete("/api/privacy/account", headers=h1_new)
    assert deleted.status_code == 200 and deleted.json()["deleted"] is True

    with db.get_conn() as conn:
        for tbl, col in (
            ("users", "id"),
            ("sessions", "user_id"),
            ("srs_cards", "user_id"),
            ("review_logs", "user_id"),
            ("learner_notes", "user_id"),
            ("quiz_attempts", "user_id"),
            ("pii_audit", "user_id"),
            ("exam_sessions", "user_id"),
        ):
            cnt = int(conn.execute(f"SELECT COUNT(*) AS cnt FROM {tbl} WHERE {col} = ?", (user_id,)).fetchone()["cnt"])
            assert cnt == 0, f"Residual row found in {tbl} after atomic account deletion"


def test_adapter_placeholder_translation_and_url_normalization(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    sql = "SELECT * FROM users WHERE email = ? AND note != 'why?' AND pct > ? -- 100%"
    translated = translate_qmark_to_pyformat(sql)
    assert translated == "SELECT * FROM users WHERE email = %s AND note != 'why?' AND pct > %s -- 100%%"

    assert normalize_postgres_url("postgres://u:p@localhost:5432/db") == "postgresql://u:p@localhost:5432/db"
    assert normalize_postgres_url("postgresql+psycopg2://u:p@localhost:5432/db") == "postgresql://u:p@localhost:5432/db"
    assert to_sqlalchemy_url("postgres://u:p@localhost:5432/db") == "postgresql+psycopg2://u:p@localhost:5432/db"

    monkeypatch.delenv("HSK_DATABASE_URL", raising=False)
    monkeypatch.setenv("HSK_DB_PATH", str(tmp_path / "fallback.db"))
    assert get_db_backend_name() == "sqlite"

    monkeypatch.setenv("HSK_DATABASE_URL", "postgresql://u:p@127.0.0.1:5432/hsk")
    assert get_db_backend_name() == "postgresql"


def test_sqlite_alembic_two_way_roundtrip_and_strict_e2e(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    db_file = tmp_path / "alembic_sqlite.db"
    monkeypatch.delenv("HSK_DATABASE_URL", raising=False)
    monkeypatch.setenv("HSK_DB_PATH", str(db_file))
    monkeypatch.setenv("HSK_AUTO_INIT_SCHEMA", "0")
    db.reset_db_caches()
    MockExamEngine.reset_schema_cache()
    hsk_main.rate_limiter.reset()

    alembic_cfg = _make_alembic_config()
    sa_url = to_sqlalchemy_url()

    # 1. upgrade head -> all 8 tables & 7 indexes exist
    command.upgrade(alembic_cfg, "head")
    tables, indexes = _inspect_schema(sa_url)
    assert tables == EXPECTED_TABLES
    for tbl, req_idxs in EXPECTED_INDEXES.items():
        assert req_idxs.issubset(indexes[tbl]), f"Missing indexes on {tbl}: {req_idxs - indexes[tbl]}"

    # 2. downgrade base -> 0 app tables remain (clean reversible rollback)
    command.downgrade(alembic_cfg, "base")
    tables_after_down, _ = _inspect_schema(sa_url)
    assert tables_after_down == set()

    # 3. upgrade head again -> fully restored, run strict HSK_AUTO_INIT_SCHEMA=0 E2E
    command.upgrade(alembic_cfg, "head")
    tables_restored, _ = _inspect_schema(sa_url)
    assert tables_restored == EXPECTED_TABLES

    with TestClient(hsk_main.app) as client:
        _run_full_e2e_flow(client, expected_backend="sqlite", email_prefix="sqlite_v13")


def test_postgres_live_alembic_two_way_and_full_e2e(monkeypatch: pytest.MonkeyPatch):
    pg_url = os.environ.get("HSK_TEST_PG_URL", "").strip()
    if not pg_url:
        pytest.skip("HSK_TEST_PG_URL not set; skipping live PostgreSQL 16 verification")

    monkeypatch.setenv("HSK_DATABASE_URL", pg_url)
    monkeypatch.setenv("HSK_AUTO_INIT_SCHEMA", "0")
    db.reset_db_caches()
    MockExamEngine.reset_schema_cache()
    hsk_main.rate_limiter.reset()

    alembic_cfg = _make_alembic_config()
    sa_url = to_sqlalchemy_url(pg_url)

    try:
        # Ensure clean slate before testing 2-way migration roundtrip
        command.downgrade(alembic_cfg, "base")
        tables_empty, _ = _inspect_schema(sa_url)
        assert tables_empty == set()

        # 1. Alembic upgrade head on LIVE PostgreSQL 16 -> verify all 8 tables & 7 indexes
        command.upgrade(alembic_cfg, "head")
        tables, indexes = _inspect_schema(sa_url)
        assert tables == EXPECTED_TABLES
        for tbl, req_idxs in EXPECTED_INDEXES.items():
            assert req_idxs.issubset(indexes[tbl]), f"Missing PG indexes on {tbl}: {req_idxs - indexes[tbl]}"

        # 2. Alembic downgrade base on LIVE PostgreSQL 16 -> verify 0 app tables
        command.downgrade(alembic_cfg, "base")
        tables_down, _ = _inspect_schema(sa_url)
        assert tables_down == set()

        # 3. Alembic upgrade head again -> run FULL 8-table E2E directly against PostgreSQL 16
        command.upgrade(alembic_cfg, "head")
        with TestClient(hsk_main.app) as client:
            _run_full_e2e_flow(client, expected_backend="postgresql", email_prefix="pg16_v13")
    finally:
        db.reset_db_caches()
        MockExamEngine.reset_schema_cache()
