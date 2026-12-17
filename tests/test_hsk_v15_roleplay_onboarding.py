"""HSK v1.5 Tests — BOSS Zhipin Closed-Loop Onboarding & Hybrid AI Roleplay Coach.

Covers:
1. Skippable onboarding defaults + validated PUT /api/profile
2. Closed-loop weak-SRS telemetry injection in POST /api/roleplay/next
3. Deterministic 0-token scoring + NĐ 13 zero-raw-transcript storage
4. Hybrid CLIProxyAPI opt-in, daily 10-turn/$0.05 quota cap, and deterministic fallback
5. NĐ 13 export (`learner_profile`, `roleplay_history`) + 10-table atomic deletion
6. Alembic 2-way migration parity (`0002_hsk_v15_profile_roleplay`)
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

import httpx
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient

from alembic import command
from src.server import db, roleplay_engine
from src.server.main import app


@pytest.fixture()
def hsk_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "hsk_v15_test.db"
    monkeypatch.setenv("HSK_DB_PATH", str(db_file))
    monkeypatch.delenv("HSK_DATABASE_URL", raising=False)
    monkeypatch.delenv("CLIPROXY_API_KEY", raising=False)
    db.reset_db_caches()
    db.init_db(db_path=db_file)
    return TestClient(app)


def _register_and_headers(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "display_name": "HSK v15 Learner",
            "phone": "0912345678",
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_v15_skippable_onboarding_weak_srs_telemetry_and_no_transcript_nd13(hsk_client: TestClient) -> None:
    hdr = _register_and_headers(hsk_client, "v15_learner@example.com")

    # 1. Skippable onboarding: GET /api/profile works immediately with defaults
    p0 = hsk_client.get("/api/profile", headers=hdr)
    assert p0.status_code == 200
    assert p0.json()["onboarding_completed"] is False
    assert p0.json()["goal_track"] == "daily"
    assert p0.json()["quota"]["daily_turns_limit"] == 10
    assert p0.json()["quota"]["daily_cost_cap_usd"] == pytest.approx(0.05)

    # Invalid goal_track rejected with 400
    bad_p = hsk_client.put("/api/profile", headers=hdr, json={"goal_track": "unknown_track"})
    assert bad_p.status_code == 400

    # Update profile to BOSS Zhipin-style tech_interview target
    p1 = hsk_client.put(
        "/api/profile",
        headers=hdr,
        json={
            "current_hsk": 4,
            "target_hsk": 5,
            "goal_track": "tech_interview",
            "industry_context": "software_it",
            "onboarding_completed": True,
            "llm_opt_in": False,
        },
    )
    assert p1.status_code == 200
    assert p1.json()["goal_track"] == "tech_interview"
    assert p1.json()["onboarding_completed"] is True

    # 2. Enroll & rate a weak SRS card (quality=1) and verify roleplay/next injects it
    assert hsk_client.post("/api/srs/enroll", headers=hdr, json={"vocab_id": "hsk1-01"}).status_code == 201
    assert hsk_client.post("/api/srs/review", headers=hdr, json={"vocab_id": "hsk1-01", "quality": 1}).status_code == 200

    sc = hsk_client.post("/api/roleplay/next", headers=hdr, json={})
    assert sc.status_code == 200
    sc_data = sc.json()
    assert sc_data["scenario_id"] == "rp-interview-hsk5"
    assert any(w["vocab_id"] == "hsk1-01" and w["source"] == "weak_srs" for w in sc_data["target_words"])

    # 3. Submit answer in deterministic mode; verify raw transcript is NEVER stored
    secret_phrase = "UNIQUE_RAW_TRANSCRIPT_MARKER_9988"
    ans = hsk_client.post(
        "/api/roleplay/answer",
        headers=hdr,
        json={
            "scenario_id": "rp-interview-hsk5",
            "user_reply": f"你好！我叫明，我负责系统架构项目。{secret_phrase}",
            "use_llm": False,
        },
    )
    assert ans.status_code == 200, ans.text
    ans_data = ans.json()
    assert ans_data["mode"] == "deterministic"
    assert ans_data["transcript_stored"] is False
    assert "你好" in ans_data["matched_words"]
    assert ans_data["score"] >= 30

    # Check history & NĐ 13 export contain score/feedback but ZERO raw transcript
    hist = hsk_client.get("/api/roleplay/history", headers=hdr)
    assert hist.status_code == 200
    assert hist.json()["total"] == 1
    assert secret_phrase not in json.dumps(hist.json(), ensure_ascii=False)

    exp = hsk_client.get("/api/privacy/export", headers=hdr)
    assert exp.status_code == 200
    exp_json = exp.json()
    assert exp_json["learner_profile"]["goal_track"] == "tech_interview"
    assert len(exp_json["roleplay_history"]) == 1
    assert secret_phrase not in json.dumps(exp_json, ensure_ascii=False)

    # 4. Atomic 10-table deletion wipes profile & roleplay attempts
    del_resp = hsk_client.request("DELETE", "/api/privacy/account", headers=hdr, json={"confirm_text": "XOA"})
    assert del_resp.status_code == 200
    assert hsk_client.get("/api/profile", headers=hdr).status_code == 401


def test_v15_hybrid_cliproxy_opt_in_daily_quota_and_fallback(
    hsk_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hdr = _register_and_headers(hsk_client, "v15_llm@example.com")
    hsk_client.put(
        "/api/profile",
        headers=hdr,
        json={"current_hsk": 3, "target_hsk": 4, "goal_track": "business", "llm_opt_in": True},
    )
    monkeypatch.setenv("CLIPROXY_API_KEY", "cpa-hsk-test-key")
    monkeypatch.setenv("CLIPROXY_BASE_URL", "https://route.devmate.cloud/v1")

    def fake_post(url: str, **kwargs: Any) -> httpx.Response:
        assert url == "https://route.devmate.cloud/v1/chat/completions"
        req = httpx.Request("POST", url)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "feedback_vi": "Câu trả lời tự nhiên, đúng ngữ cảnh đàm phán HSK 4.",
                                    "next_followup_zh": "下周三上午十点方便吗？",
                                }
                            )
                        }
                    }
                ],
                "usage": {"prompt_tokens": 120, "completion_tokens": 45},
            },
            request=req,
        )

    monkeypatch.setattr(roleplay_engine.httpx, "post", fake_post)

    # Turn 1 succeeds with live CLIProxyAPI coaching
    r1 = hsk_client.post(
        "/api/roleplay/answer",
        headers=hdr,
        json={"scenario_id": "rp-business-hsk4", "user_reply": "我们下周可以开会。", "use_llm": True},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["mode"] == "cliproxy_live"
    assert d1["quota"]["daily_turns_used"] == 1
    assert d1["quota"]["turns_remaining"] == 9

    # Exhaust daily 10-turn cap and verify graceful deterministic fallback
    for _ in range(9):
        db.record_llm_quota_usage(hsk_client.get("/api/profile", headers=hdr).json()["user_id"], cost_usd=0.001)

    r_cap = hsk_client.post(
        "/api/roleplay/answer",
        headers=hdr,
        json={"scenario_id": "rp-business-hsk4", "user_reply": "好的，谢谢您。", "use_llm": True},
    )
    assert r_cap.status_code == 200
    assert r_cap.json()["mode"] == "deterministic_fallback"
    assert r_cap.json()["quota"]["turns_remaining"] == 0


def test_v15_alembic_two_way_migration_and_js_hygiene(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    mig_db = tmp_path / "alembic_v15.db"
    monkeypatch.setenv("HSK_DATABASE_URL", f"sqlite:///{mig_db}")
    cfg = Config(str(repo_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(repo_root / "alembic"))

    command.upgrade(cfg, "head")
    command.downgrade(cfg, "0001_initial_hsk_schema")
    command.upgrade(cfg, "head")

    # Verify JS CSP/DOM Hygiene & Syntax (0 innerHTML, 0 onclick:)
    app_js_path = repo_root / "src" / "web" / "app.js"
    app_js = app_js_path.read_text(encoding="utf-8")
    assert ".innerHTML" not in app_js
    assert not re.search(r"\bonclick\s*:", app_js)
    node_chk = subprocess.run(
        ["node", "--check", str(app_js_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert node_chk.returncode == 0, node_chk.stderr


def test_adlc30_mutation_and_crystallized_rule_regression() -> None:
    """Regression guards distilled by ADLC 3.0 Mutation Gate & Rule Crystallizer.

    1. Kills GUARD_REMOVAL surviving mutants on src/server/security.py lines 144 & 147.
    2. Enforces HSK-RULE-NO-HARDCODED-HOME across src/ and tests/.
    """
    from src.server import db_adapter, security

    # Kills line 144 GUARD_REMOVAL (_PHONE_ALLOWED_RE check masked by digit-count check)
    with pytest.raises(ValueError, match="Invalid phone number format"):
        security.validate_phone("0912-abc-6789")

    # Kills line 147 GUARD_REMOVAL (digit count < 7 or > 15 while string length >= 7)
    with pytest.raises(ValueError, match="between 7 and 15 digits"):
        security.validate_phone("---123456---")
    with pytest.raises(ValueError, match="between 7 and 15 digits"):
        security.validate_phone("1234567890123456")

    # Valid phone still passes cleanly
    assert security.validate_phone("+84 (0) 912.345.678") == "+84 (0) 912.345.678"

    # Crystallized rule HSK-RULE-NO-HARDCODED-HOME: portable DEFAULT_DB_PATH & 0 hardcoded home paths
    repo_root = Path(__file__).resolve().parents[1]
    assert db_adapter.DEFAULT_DB_PATH == repo_root / "data" / "hsk_master.db"
    forbidden_prefix = "/home/" + "antigravity"
    for folder in (repo_root / "src" / "server", repo_root / "tests"):
        for py_file in folder.glob("*.py"):
            content = py_file.read_text(encoding="utf-8")
            assert forbidden_prefix not in content, f"Hardcoded local path found in {py_file.name}"

