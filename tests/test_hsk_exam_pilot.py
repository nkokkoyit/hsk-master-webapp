"""ADLC 2.1 Prod Pilot Acceptance & Red-Team Suite for HSK Mock Exam Engine + Content Validator."""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from src.server.curriculum_data import QUIZ_DATA
from src.server.exam_engine import MockExamEngine, validate_hsk_curriculum_dataset


def test_hsk_content_anti_hallucination_validator():
    report = validate_hsk_curriculum_dataset()
    assert report["vocab_checked"] == 60
    assert report["quiz_checked"] == 30
    assert report["hard_errors_count"] == 0, f"Hard curriculum errors: {report['hard_errors']}"


def test_exam_full_lifecycle_scoring_and_move37_idempotency(tmp_path: Path):
    eng = MockExamEngine(tmp_path / "exam.db")
    t0 = datetime(2026, 12, 5, 10, 0, 0, tzinfo=UTC)
    started = eng.start_exam(user_id="user_a", hsk_level=1, duration_sec=1800, now=t0)
    sid = started["session_id"]

    # Ensure server NEVER leaks answer_index to client
    assert all("answer_index" not in q for q in started["questions"])

    # Build correct answers for HSK 1
    hsk1_quiz = {q["id"]: q["correct_index"] for q in QUIZ_DATA if q["hsk_level"] == 1}
    answers: dict[str, object] = {}
    for q in started["questions"]:
        if q["section"] in ("listening", "reading"):
            raw_qid = q["qid"].split("-", 1)[1]
            answers[q["qid"]] = hsk1_quiz[raw_qid]
        else:
            answers[q["qid"]] = "你好，我很高兴认识你！"

    cp1 = eng.save_checkpoint(user_id="user_a", session_id=sid, checkpoint_seq=1, answers=answers, now=t0 + timedelta(seconds=30))
    assert cp1["applied"] is True
    assert cp1["idempotent_skip"] is False

    # Replay same seq=1 -> idempotent skip (Move 37 zero duplicate write storm)
    cp_dup = eng.save_checkpoint(user_id="user_a", session_id=sid, checkpoint_seq=1, answers=answers, now=t0 + timedelta(seconds=35))
    assert cp_dup["applied"] is False
    assert cp_dup["idempotent_skip"] is True

    res = eng.submit_exam(user_id="user_a", session_id=sid, now=t0 + timedelta(seconds=120))
    assert res["score_total"] == 300
    assert res["passed"] is True
    assert res["weak_skills"] == []


def test_redteam_idor_xss_and_deadline_tampering(tmp_path: Path):
    eng = MockExamEngine(tmp_path / "redteam.db")
    t0 = datetime(2026, 12, 5, 10, 0, 0, tzinfo=UTC)
    started = eng.start_exam(user_id="victim_u1", hsk_level=1, duration_sec=600, now=t0)
    sid = started["session_id"]
    writing_qid = next(q["qid"] for q in started["questions"] if q["section"] == "writing")

    # 1. IDOR Attack: attacker_u2 tries to overwrite or submit victim's exam
    with pytest.raises(PermissionError, match="FORBIDDEN_CROSS_USER_EXAM"):
        eng.save_checkpoint(user_id="attacker_u2", session_id=sid, checkpoint_seq=1, answers={writing_qid: "hack"}, now=t0 + timedelta(seconds=10))
    with pytest.raises(PermissionError, match="FORBIDDEN_CROSS_USER_EXAM"):
        eng.submit_exam(user_id="attacker_u2", session_id=sid, now=t0 + timedelta(seconds=10))

    # 2. XSS Attack in Writing answer -> must be escaped (GOTCHA-XSS-CV)
    eng.save_checkpoint(
        user_id="victim_u1",
        session_id=sid,
        checkpoint_seq=1,
        answers={writing_qid: "<script>alert('xss')</script>你好世界"},
        now=t0 + timedelta(seconds=20),
    )

    # 3. Anti-Cheat Attack: late checkpoint after server deadline -> rejected
    with pytest.raises(ValueError, match="EXAM_DEADLINE_EXPIRED"):
        eng.save_checkpoint(
            user_id="victim_u1",
            session_id=sid,
            checkpoint_seq=2,
            answers={writing_qid: "late answer"},
            now=t0 + timedelta(seconds=601),
        )

    res = eng.submit_exam(user_id="victim_u1", session_id=sid, now=t0 + timedelta(seconds=100))
    stored_writing = res["sanitized_answers"][writing_qid]
    assert "<script>" not in stored_writing
    assert "&lt;script&gt;" in stored_writing


def test_perf_200_exam_checkpoints_under_latency_budget(tmp_path: Path):
    eng = MockExamEngine(tmp_path / "perf.db")
    t0 = datetime(2026, 12, 5, 10, 0, 0, tzinfo=UTC)
    sessions = [eng.start_exam(user_id=f"u_{i}", hsk_level=(i % 6) + 1, now=t0)["session_id"] for i in range(50)]

    start = time.monotonic()
    for i, sid in enumerate(sessions):
        for seq in range(1, 5):
            eng.save_checkpoint(
                user_id=f"u_{i}",
                session_id=sid,
                checkpoint_seq=seq,
                answers={"L1": 0},
                now=t0 + timedelta(seconds=seq * 15),
            )
    elapsed_ms = (time.monotonic() - start) * 1000.0
    avg_ms = elapsed_ms / 200.0
    assert avg_ms < 25.0, f"Avg checkpoint latency too slow: {avg_ms:.2f}ms"


def test_http_api_exam_e2e_auth_idor_and_xss(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from fastapi.testclient import TestClient

    from src.server import main as hsk_main

    monkeypatch.setenv("HSK_DB_PATH", str(tmp_path / "api_exam.db"))
    with TestClient(hsk_main.app) as client:
        # 1. Public 0-token curriculum validator endpoint
        val = client.get("/api/curriculum/validate")
        assert val.status_code == 200
        assert val.json()["valid"] is True
        assert val.json()["vocab_checked"] == 60

        # 2. Register 2 users (victim + attacker)
        u1 = client.post(
            "/api/auth/register",
            json={"email": "u1@hsk.vn", "password": "Password123!", "display_name": "HocVien 1"},
        ).json()
        u2 = client.post(
            "/api/auth/register",
            json={"email": "u2@hsk.vn", "password": "Password123!", "display_name": "HocVien 2"},
        ).json()
        h1 = {"Authorization": f"Bearer {u1['token']}"}
        h2 = {"Authorization": f"Bearer {u2['token']}"}

        # 3. Start exam as user 1
        started = client.post("/api/exam/start", headers=h1, json={"hsk_level": 1, "duration_sec": 1200})
        assert started.status_code == 201, started.text
        sid = started.json()["session_id"]
        writing_qid = next(q["qid"] for q in started.json()["questions"] if q["section"] == "writing")

        # 4. Cross-user IDOR attempt by user 2 MUST return HTTP 403
        idor = client.post(
            f"/api/exam/{sid}/checkpoint",
            headers=h2,
            json={"checkpoint_seq": 1, "answers": {writing_qid: "tamper"}},
        )
        assert idor.status_code == 403

        # 5. Checkpoint with XSS payload + duplicate seq idempotent skip
        cp1 = client.post(
            f"/api/exam/{sid}/checkpoint",
            headers=h1,
            json={"checkpoint_seq": 1, "answers": {writing_qid: "<script>alert(1)</script>你好世界"}},
        )
        assert cp1.status_code == 200
        assert cp1.json()["applied"] is True
        cp_dup = client.post(
            f"/api/exam/{sid}/checkpoint",
            headers=h1,
            json={"checkpoint_seq": 1, "answers": {writing_qid: "ignored"}},
        )
        assert cp_dup.json()["idempotent_skip"] is True

        # 6. Submit exam -> escaped XSS + structured score
        sub = client.post(f"/api/exam/{sid}/submit", headers=h1, json={})
        assert sub.status_code == 200
        data = sub.json()
        assert data["status"] == "SUBMITTED"
        assert "<script>" not in data["sanitized_answers"][writing_qid]
        assert "&lt;script&gt;" in data["sanitized_answers"][writing_qid]

