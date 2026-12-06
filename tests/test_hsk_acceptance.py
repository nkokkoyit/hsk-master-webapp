"""Independent Adversarial QA & Red-Team Acceptance Suite for HSK Master Webapp.

Covers docs/openapi_contract.md v1.0 and all 4 ADLC Gotchas:
- GOTCHA-04: 1MB payload size limit (HTTP 413) & PDF/multipart blocking (HTTP 415).
- GOTCHA-19: Strict per-user isolation (zero IDOR), scrypt auth, phone masking,
  audited PII reveal, portable JSON export (no secrets), atomic erasure.
- GOTCHA-XSS-CV: Backend HTML-escaping on untrusted inputs, defensive headers,
  and static frontend XSS audit (0 innerHTML/outerHTML/eval/document.write/inline on*=).
- GOTCHA-HSK-PINYIN: Vowel priority (a > o > e), medial iu->u / ui->i, v/u:->ü,
  neutral tone 5, Unicode NFC normalization, and full curriculum integrity.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.server import db
from src.server.curriculum_data import QUIZ_BY_ID, QUIZ_DATA, VOCAB_BY_ID, VOCAB_DATA
from src.server.hsk_core import extract_tones, sm2_next_review, to_tone_marks
from src.server.main import MAX_BODY_BYTES, app

WEB_DIR = PROJECT_ROOT / "src" / "web"


@pytest.fixture(scope="module")
def temp_db_path(tmp_path_factory: pytest.TempPathFactory) -> Generator[Path, None, None]:
    """Provide an isolated temporary SQLite DB path for the entire test module."""
    db_file = tmp_path_factory.mktemp("hsk_qa_db") / "test_hsk_master.db"
    prev_env = os.environ.get("HSK_DB_PATH")
    os.environ["HSK_DB_PATH"] = str(db_file)
    db._initialized_paths.clear()
    db.init_db(db_file)
    try:
        yield db_file
    finally:
        if prev_env is None:
            os.environ.pop("HSK_DB_PATH", None)
        else:
            os.environ["HSK_DB_PATH"] = prev_env
        db._initialized_paths.clear()


@pytest.fixture(scope="module")
def client(temp_db_path: Path) -> Generator[TestClient, None, None]:
    """FastAPI TestClient backed by the isolated temporary SQLite database."""
    assert temp_db_path.exists()
    with TestClient(app) as test_client:
        yield test_client


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_user(
    client: TestClient,
    *,
    email: str,
    password: str = "StrongPass123!",
    display_name: str = "Học Viên Test",
    phone: str | None = "+84 (0) 912.345.678",
) -> dict:
    resp = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "display_name": display_name,
            "phone": phone,
        },
    )
    assert resp.status_code == 201, f"Register failed: {resp.status_code} {resp.text}"
    return resp.json()


# ===========================================================================
# 1. Health, Security Headers & Static Frontend Serving + Static XSS Audit
# ===========================================================================


def test_health_and_security_headers(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "hsk-master-webapp"
    assert body["version"] == "1.0.0"
    assert body["curriculum"] == {
        "levels": 6,
        "vocab_count": 60,
        "grammar_count": 12,
        "quiz_count": 30,
    }
    assert body["timestamp"].endswith("Z")

    # Security headers verification
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    csp = resp.headers.get("content-security-policy", "")
    assert "default-src 'self'" in csp
    assert "script-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "object-src 'none'" in csp


def test_static_frontend_serving_and_path_traversal_guard(client: TestClient) -> None:
    resp_html = client.get("/")
    assert resp_html.status_code == 200
    assert "text/html" in resp_html.headers.get("content-type", "")
    assert "HSK Master" in resp_html.text
    assert resp_html.headers.get("x-content-type-options") == "nosniff"

    resp_css = client.get("/styles.css")
    assert resp_css.status_code == 200
    assert len(resp_css.text) > 100

    resp_js = client.get("/app.js")
    assert resp_js.status_code == 200
    assert "apiRequest" in resp_js.text

    # Red-team path traversal attempts MUST be blocked
    for traversal_path in (
        "/static/../server/main.py",
        "/static/..%2fserver/main.py",
        "/static/../../etc/passwd",
        "/../server/db.py",
    ):
        resp = client.get(traversal_path)
        assert resp.status_code in (400, 404), (
            f"Path traversal not blocked for {traversal_path}: {resp.status_code}"
        )


def test_frontend_static_xss_audit() -> None:
    """GOTCHA-XSS-CV: Verify 0 unsafe DOM sinks in app.js and 0 inline on*= in index.html."""
    app_js = (WEB_DIR / "app.js").read_text(encoding="utf-8")
    index_html = (WEB_DIR / "index.html").read_text(encoding="utf-8")

    # Strip JS comments so we audit executable code accurately, and also verify raw sinks
    js_no_block_comments = re.sub(r"/\*.*?\*/", "", app_js, flags=re.DOTALL)
    js_no_comments = re.sub(r"//[^\n]*", "", js_no_block_comments)

    forbidden_js_patterns = {
        "innerHTML": re.compile(r"\binnerHTML\b"),
        "outerHTML": re.compile(r"\bouterHTML\b"),
        "insertAdjacentHTML": re.compile(r"\binsertAdjacentHTML\b"),
        "document.write": re.compile(r"\bdocument\s*\.\s*write(?:ln)?\s*\("),
        "eval(": re.compile(r"\beval\s*\("),
        "new Function": re.compile(r"\bnew\s+Function\s*\("),
    }
    for name, pattern in forbidden_js_patterns.items():
        matches = pattern.findall(js_no_comments)
        assert not matches, f"Unsafe JS sink '{name}' found in src/web/app.js: {matches}"

    # Check index.html for inline event handlers (onclick=, onerror=, onload=, etc.)
    inline_handlers = re.findall(r"<[^>]+\s+on[a-zA-Z]+\s*=", index_html)
    assert not inline_handlers, (
        f"Inline on*= event handler(s) found in src/web/index.html: {inline_handlers}"
    )

    # Check index.html has no inline executable <script> content
    script_blocks = re.findall(
        r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>",
        index_html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    non_empty_inline = [b.strip() for b in script_blocks if b.strip()]
    assert not non_empty_inline, f"Inline <script> code found in index.html: {non_empty_inline}"


# ===========================================================================
# 2. Authentication Lifecycle, Phone Masking & Unauthenticated Guards
# ===========================================================================


def test_auth_lifecycle_and_phone_masking(client: TestClient) -> None:
    reg = _register_user(
        client,
        email="Auth.Lifecycle@Example.com",
        password="SecurePassword#2026",
        display_name="Minh Nguyễn",
        phone="+84 (0) 912.345.678",
    )
    token = reg["token"]
    user = reg["user"]
    assert token and len(token) >= 32
    assert user["email"] == "auth.lifecycle@example.com"
    assert user["display_name"] == "Minh Nguyễn"
    assert user["phone_masked"] == "0912***678"
    assert user["has_phone"] is True
    assert user["is_demo"] is False
    assert "phone" not in user
    assert "password_hash" not in user
    assert "password_salt" not in user

    # Duplicate email -> 409 Conflict
    dup = client.post(
        "/api/auth/register",
        json={
            "email": "auth.lifecycle@example.com",
            "password": "AnotherPassword123!",
            "display_name": "Dup User",
        },
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "EMAIL_EXISTS"

    # Login valid -> 200
    login_ok = client.post(
        "/api/auth/login",
        json={
            "email": "auth.lifecycle@example.com",
            "password": "SecurePassword#2026",
        },
    )
    assert login_ok.status_code == 200
    login_token = login_ok.json()["token"]
    assert login_ok.json()["user"]["phone_masked"] == "0912***678"
    assert "phone" not in login_ok.json()["user"]

    # Wrong password -> 401
    login_bad = client.post(
        "/api/auth/login",
        json={
            "email": "auth.lifecycle@example.com",
            "password": "WrongPassword999!",
        },
    )
    assert login_bad.status_code == 401
    assert login_bad.json()["code"] == "INVALID_CREDENTIALS"

    # /api/auth/me returns masked phone and never raw phone
    me = client.get("/api/auth/me", headers=_auth_header(login_token))
    assert me.status_code == 200
    me_user = me.json()["user"]
    assert me_user["phone_masked"] == "0912***678"
    assert "phone" not in me_user
    assert "password_hash" not in me_user

    # Demo login -> 200 with masked phone and pre-enrolled starter HSK 1 cards
    demo = client.post("/api/auth/demo", json={})
    assert demo.status_code == 200
    demo_data = demo.json()
    assert demo_data["user"]["is_demo"] is True
    assert demo_data["user"]["phone_masked"] == "0912***678"
    assert "phone" not in demo_data["user"]
    demo_due = client.get("/api/srs/due", headers=_auth_header(demo_data["token"]))
    assert demo_due.status_code == 200
    assert demo_due.json()["due_count"] >= 1


def test_unauthenticated_and_invalid_token_return_401(client: TestClient) -> None:
    protected_calls = [
        ("GET", "/api/auth/me", None),
        ("POST", "/api/notes/hsk1-01", {"note": "hello"}),
        ("GET", "/api/srs/due", None),
        ("POST", "/api/srs/enroll", {"vocab_id": "hsk1-01"}),
        ("POST", "/api/srs/review", {"vocab_id": "hsk1-01", "quality": 4}),
        (
            "POST",
            "/api/quiz/submit",
            {"level": 1, "answers": [{"question_id": "quiz-hsk1-01", "selected_index": 0}]},
        ),
        ("GET", "/api/progress", None),
        ("POST", "/api/privacy/reveal-phone", {"reason": "Check phone"}),
        ("GET", "/api/privacy/export", None),
        ("DELETE", "/api/privacy/account", None),
    ]
    for method, path, payload in protected_calls:
        resp = client.request(method, path, json=payload)
        assert resp.status_code == 401, f"{method} {path} returned {resp.status_code} without auth"

    # Invalid/malformed Bearer tokens on optional-auth routes must also return 401
    for bad_header in (
        {"Authorization": "Bearer totally_invalid_token_12345"},
        {"Authorization": "Basic dXNlcjpwYXNz"},
        {"Authorization": "Bearer "},
    ):
        resp = client.get("/api/curriculum/levels", headers=bad_header)
        assert resp.status_code == 401
        resp2 = client.get("/api/curriculum/vocab", headers=bad_header)
        assert resp2.status_code == 401


# ===========================================================================
# 3. Curriculum HSK 1-6 & Data Integrity
# ===========================================================================


def test_curriculum_levels_vocab_grammar_and_search(client: TestClient) -> None:
    # Levels 1..6
    lvls_resp = client.get("/api/curriculum/levels")
    assert lvls_resp.status_code == 200
    levels = lvls_resp.json()["levels"]
    assert len(levels) == 6
    assert [lvl["level"] for lvl in levels] == [1, 2, 3, 4, 5, 6]
    assert [lvl["cefr"] for lvl in levels] == ["A1", "A2", "B1", "B2", "C1", "C2"]
    for lvl in levels:
        assert lvl["vocab_count"] == 10
        assert lvl["grammar_count"] == 2
        assert lvl["quiz_count"] == 5

    # Vocab: 60 total, 10 per level
    all_vocab_resp = client.get("/api/curriculum/vocab")
    assert all_vocab_resp.status_code == 200
    assert all_vocab_resp.json()["total"] == 60
    assert len(all_vocab_resp.json()["items"]) == 60

    for lvl_num in range(1, 7):
        resp = client.get(f"/api/curriculum/vocab?level={lvl_num}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["level"] == lvl_num
        assert data["total"] == 10
        assert all(item["hsk_level"] == lvl_num for item in data["items"])

    # Search q= across hanzi, pinyin_numbered, tone-marked pinyin, meaning_vi
    for query in ("你好", "ni3 hao3", "nǐ hǎo", "Xin chào"):
        s_resp = client.get("/api/curriculum/vocab", params={"q": query})
        assert s_resp.status_code == 200
        ids = [item["id"] for item in s_resp.json()["items"]]
        assert "hsk1-01" in ids, f"Search q={query!r} did not match hsk1-01"

    # Grammar: 12 total, 2 per level
    all_gram = client.get("/api/curriculum/grammar")
    assert all_gram.status_code == 200
    assert all_gram.json()["total"] == 12
    for lvl_num in range(1, 7):
        g_resp = client.get(f"/api/curriculum/grammar?level={lvl_num}")
        assert g_resp.status_code == 200
        assert g_resp.json()["total"] == 2
        assert all(item["hsk_level"] == lvl_num for item in g_resp.json()["items"])

    # Invalid levels rejected with 400
    assert client.get("/api/curriculum/vocab?level=7").status_code == 400
    assert client.get("/api/curriculum/grammar?level=0").status_code == 400


def test_curriculum_pinyin_nfc_consistency() -> None:
    """Verify all 60 VOCAB_DATA items obey GOTCHA-HSK-PINYIN NFC & tone rules."""
    assert len(VOCAB_DATA) == 60
    for item in VOCAB_DATA:
        assert unicodedata.is_normalized("NFC", item["pinyin"]), (
            f"Vocab {item['id']} pinyin is not Unicode NFC: {item['pinyin']!r}"
        )
        converted = to_tone_marks(item["pinyin_numbered"])
        assert converted == item["pinyin"], (
            f"Vocab {item['id']} mismatch: to_tone_marks({item['pinyin_numbered']!r}) "
            f"= {converted!r} != {item['pinyin']!r}"
        )
        tones = extract_tones(item["pinyin_numbered"])
        assert tones == item["tone_pattern"], (
            f"Vocab {item['id']} tone_pattern mismatch: {tones} != {item['tone_pattern']}"
        )

    assert len(QUIZ_DATA) == 30
    for q in QUIZ_DATA:
        assert q["vocab_id"] in VOCAB_BY_ID, f"Quiz {q['id']} references unknown vocab {q['vocab_id']}"
        assert len(q["options"]) == 4
        assert 0 <= int(q["correct_index"]) <= 3
        assert isinstance(q["explanation_vi"], str) and len(q["explanation_vi"].strip()) > 5


# ===========================================================================
# 4. Pinyin & Tone Rules (GOTCHA-HSK-PINYIN)
# ===========================================================================


@pytest.mark.parametrize(
    ("raw", "expected_marked", "expected_tones"),
    [
        ("ni3 hao3", "nǐ hǎo", [3, 3]),
        ("liu2", "liú", [2]),
        ("dui4", "duì", [4]),
        ("lv4", "lǜ", [4]),
        ("lu:3", "lǚ", [3]),
        ("ma5", "ma", [5]),
        ("shui3", "shuǐ", [3]),
        ("jiu3", "jiǔ", [3]),
        ("xue2 xi2", "xué xí", [2, 2]),
        ("ni3 hao3 lv4 cha2 liu2 shui3 ma5", "nǐ hǎo lǜ chá liú shuǐ ma", [3, 3, 4, 2, 2, 3, 5]),
    ],
)
def test_pinyin_tone_rules_api_and_core(
    client: TestClient,
    raw: str,
    expected_marked: str,
    expected_tones: list[int],
) -> None:
    # Direct core verification
    direct = to_tone_marks(raw)
    assert direct == expected_marked
    assert unicodedata.is_normalized("NFC", direct)
    assert extract_tones(raw) == expected_tones

    # HTTP API verification
    resp = client.post("/api/pinyin/convert", json={"text": raw})
    assert resp.status_code == 200
    data = resp.json()
    assert data["tone_marked"] == expected_marked
    assert unicodedata.is_normalized("NFC", data["tone_marked"])
    assert data["tones"] == expected_tones


# ===========================================================================
# 5. SM-2 SRS Flow, Composite Index & <50ms Latency
# ===========================================================================


def test_srs_sm2_lifecycle_and_index_latency(client: TestClient, temp_db_path: Path) -> None:
    reg = _register_user(client, email="srs.learner@example.com")
    headers = _auth_header(reg["token"])

    # Idempotent enroll: first call -> 201, already_enrolled=False
    e1 = client.post("/api/srs/enroll", headers=headers, json={"vocab_id": "hsk1-01"})
    assert e1.status_code == 201
    e1_data = e1.json()
    assert e1_data["already_enrolled"] is False
    assert e1_data["card"]["repetitions"] == 0
    assert e1_data["card"]["interval_days"] == 0
    assert e1_data["card"]["ease_factor"] == pytest.approx(2.5)

    # Second enroll on same vocab -> 200, already_enrolled=True (idempotent, no duplicate)
    e2 = client.post("/api/srs/enroll", headers=headers, json={"vocab_id": "hsk1-01"})
    assert e2.status_code == 200
    assert e2.json()["already_enrolled"] is True

    # Card is immediately due
    due = client.get("/api/srs/due?level=1", headers=headers)
    assert due.status_code == 200
    assert due.json()["due_count"] == 1
    assert due.json()["cards"][0]["vocab_id"] == "hsk1-01"

    # SM-2 progression with quality=5 (grows interval 1 -> 6 -> round(6*EF) & grows EF)
    r1 = client.post(
        "/api/srs/review", headers=headers, json={"vocab_id": "hsk1-01", "quality": 5}
    )
    assert r1.status_code == 200
    c1 = r1.json()["card"]
    assert c1["repetitions"] == 1
    assert c1["interval_days"] == 1
    assert c1["ease_factor"] == pytest.approx(2.6)

    r2 = client.post(
        "/api/srs/review", headers=headers, json={"vocab_id": "hsk1-01", "quality": 5}
    )
    assert r2.status_code == 200
    c2 = r2.json()["card"]
    assert c2["repetitions"] == 2
    assert c2["interval_days"] == 6
    assert c2["ease_factor"] == pytest.approx(2.7)

    r3 = client.post(
        "/api/srs/review", headers=headers, json={"vocab_id": "hsk1-01", "quality": 5}
    )
    assert r3.status_code == 200
    c3 = r3.json()["card"]
    assert c3["repetitions"] == 3
    assert c3["interval_days"] == round(6 * 2.7)
    assert c3["ease_factor"] == pytest.approx(2.8)

    # SM-2 lapse with quality=1 -> resets repetitions=0, interval=1, EF decreases but >= 1.3
    r_fail = client.post(
        "/api/srs/review", headers=headers, json={"vocab_id": "hsk1-01", "quality": 1}
    )
    assert r_fail.status_code == 200
    cf = r_fail.json()["card"]
    assert cf["repetitions"] == 0
    assert cf["interval_days"] == 1
    assert cf["ease_factor"] < c3["ease_factor"]
    assert cf["ease_factor"] >= 1.3

    # Repeated blackout (quality=0) MUST clamp EF at >= 1.3
    ef = cf["ease_factor"]
    for _ in range(10):
        _, ef, reps, _ = sm2_next_review(1, ef, 0, 0)
        assert reps == 0
        assert ef >= 1.3
    assert ef == pytest.approx(1.3)

    # Invalid quality & unknown vocab_id
    assert (
        client.post(
            "/api/srs/review", headers=headers, json={"vocab_id": "hsk1-01", "quality": 6}
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/srs/review", headers=headers, json={"vocab_id": "hsk1-01", "quality": True}
        ).status_code
        == 400
    )
    assert (
        client.post("/api/srs/enroll", headers=headers, json={"vocab_id": "nonexistent-99"}).status_code
        == 404
    )

    # Enroll remaining vocab items and verify composite index usage + <50ms query latency
    for item in VOCAB_DATA[:25]:
        client.post("/api/srs/enroll", headers=headers, json={"vocab_id": item["id"]})

    conn = sqlite3.connect(str(temp_db_path))
    try:
        plan_rows = conn.execute(
            """
            EXPLAIN QUERY PLAN
            SELECT * FROM srs_cards
            WHERE user_id = ? AND hsk_level = ? AND due_at <= ?
            ORDER BY due_at ASC
            """,
            (reg["user"]["id"], 1, "2099-01-01T00:00:00Z"),
        ).fetchall()
        plan_text = " ".join(str(r) for r in plan_rows)
        assert "idx_srs_user_level_due" in plan_text, (
            f"Composite index idx_srs_user_level_due not used in plan: {plan_text}"
        )
    finally:
        conn.close()

    t0 = time.perf_counter()
    due_resp = client.get("/api/srs/due?level=1", headers=headers)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert due_resp.status_code == 200
    assert elapsed_ms < 50.0, f"GET /api/srs/due?level=1 took {elapsed_ms:.2f}ms (>= 50ms)"


# ===========================================================================
# 6. Quiz + Auto-SRS Enrollment & Progress Analytics
# ===========================================================================


def test_quiz_hides_answers_auto_enrolls_missed_and_updates_progress(client: TestClient) -> None:
    reg = _register_user(client, email="quiz.learner@example.com")
    headers = _auth_header(reg["token"])

    # Fetch quiz -> MUST NOT leak correct_index or explanation_vi
    q_resp = client.get("/api/quiz?level=1&limit=5", headers=headers)
    assert q_resp.status_code == 200
    q_data = q_resp.json()
    assert q_data["level"] == 1
    assert q_data["total"] == 5
    questions = q_data["questions"]
    for q in questions:
        assert "correct_index" not in q
        assert "explanation_vi" not in q
        assert len(q["options"]) == 4

    # Deterministically answer first 3 correctly and last 2 wrongly
    answers = []
    expected_missed: list[str] = []
    for idx, q in enumerate(questions):
        truth = QUIZ_BY_ID[q["id"]]
        correct_idx = int(truth["correct_index"])
        if idx < 3:
            chosen = correct_idx
        else:
            chosen = (correct_idx + 1) % 4
            if truth["vocab_id"] not in expected_missed:
                expected_missed.append(truth["vocab_id"])
        answers.append({"question_id": q["id"], "selected_index": chosen})

    sub_resp = client.post(
        "/api/quiz/submit",
        headers=headers,
        json={"level": 1, "answers": answers},
    )
    assert sub_resp.status_code == 200
    sub = sub_resp.json()
    assert sub["score"] == 3
    assert sub["total"] == 5
    assert sub["pct"] == pytest.approx(60.0)
    assert sub["auto_enrolled_srs_ids"] == expected_missed
    assert len(sub["details"]) == 5
    for detail in sub["details"]:
        assert isinstance(detail["explanation_vi"], str)
        assert len(detail["explanation_vi"]) > 5

    # Verify missed vocab_ids were automatically enrolled into user's due SRS deck
    due_resp = client.get("/api/srs/due?level=1", headers=headers)
    assert due_resp.status_code == 200
    due_ids = {card["vocab_id"] for card in due_resp.json()["cards"]}
    for vid in expected_missed:
        assert vid in due_ids, f"Missed quiz vocab {vid} was not auto-enrolled into SRS deck"

    # Verify /api/progress reflects quiz + auto-enrolled SRS + streak
    prog_resp = client.get("/api/progress", headers=headers)
    assert prog_resp.status_code == 200
    prog = prog_resp.json()
    assert prog["total_vocab"] == 60
    assert prog["total_enrolled"] == len(expected_missed)
    assert prog["quiz_attempts_count"] == 1
    assert prog["quiz_avg_score"] == pytest.approx(60.0)
    assert prog["streak_days"] >= 1
    assert len(prog["levels"]) == 6


# ===========================================================================
# 7. Learner Notes & XSS Red-Team (GOTCHA-XSS-CV)
# ===========================================================================


def test_xss_red_team_in_display_name_notes_and_audit_reason(client: TestClient) -> None:
    xss_payload = "<script>alert('xss')</script><img src=x onerror=alert(1)>Ghi chú"
    xss_name = "<script>alert(1)</script><img src=x onerror=alert(2)>Minh"

    reg = _register_user(
        client,
        email="xss.victim@example.com",
        display_name=xss_name,
        phone="0912345678",
    )
    headers = _auth_header(reg["token"])

    # Display name must neutralize raw HTML tags
    assert "<script" not in reg["user"]["display_name"].lower()
    assert "<img" not in reg["user"]["display_name"].lower()
    assert "&lt;script&gt;" in reg["user"]["display_name"]
    assert "&lt;img" in reg["user"]["display_name"]

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert "<script" not in me.json()["user"]["display_name"].lower()
    assert "<img" not in me.json()["user"]["display_name"].lower()

    # Save XSS payload in POST /api/notes/hsk1-01
    note_resp = client.post(
        "/api/notes/hsk1-01",
        headers=headers,
        json={"note": xss_payload},
    )
    assert note_resp.status_code == 200
    saved_note = note_resp.json()["note"]
    assert "<script" not in saved_note.lower()
    assert "<img" not in saved_note.lower()
    assert "&lt;script&gt;" in saved_note
    assert "&lt;img" in saved_note
    assert "Ghi chú" in saved_note

    # Verify escaped note is returned in vocab list and SRS card
    vocab_resp = client.get("/api/curriculum/vocab?level=1", headers=headers)
    assert vocab_resp.status_code == 200
    hsk1_01 = next(item for item in vocab_resp.json()["items"] if item["id"] == "hsk1-01")
    assert "<script" not in hsk1_01["note"].lower()
    assert "<img" not in hsk1_01["note"].lower()
    assert "&lt;script&gt;" in hsk1_01["note"]

    # Verify XSS in query parameter `q` is also escaped in response envelope
    q_xss = client.get(
        "/api/curriculum/vocab",
        headers=headers,
        params={"q": "<script>alert(9)</script>"},
    )
    assert q_xss.status_code == 200
    assert "<script" not in q_xss.json()["query"].lower()
    assert "&lt;script&gt;" in q_xss.json()["query"]

    # Also test XSS in reveal-phone reason (persisted in pii_audit)
    reveal_resp = client.post(
        "/api/privacy/reveal-phone",
        headers=headers,
        json={"reason": "<script>evil()</script>Kiểm tra SĐT"},
    )
    assert reveal_resp.status_code == 200
    export_resp = client.get("/api/privacy/export", headers=headers)
    assert export_resp.status_code == 200
    export_text = json.dumps(export_resp.json(), ensure_ascii=False)
    assert "<script" not in export_text.lower()
    assert "<img" not in export_text.lower()


# ===========================================================================
# 8. IDOR Cross-User Isolation (GOTCHA-19)
# ===========================================================================


def test_idor_cross_user_isolation(client: TestClient) -> None:
    user_a = _register_user(
        client,
        email="idor.user.a@example.com",
        display_name="User Alpha Secret",
        phone="0988111222",
    )
    user_b = _register_user(
        client,
        email="idor.user.b@example.com",
        display_name="User Beta",
        phone="0977333444",
    )
    headers_a = _auth_header(user_a["token"])
    headers_b = _auth_header(user_b["token"])

    # User A creates private note, enrolls SRS cards, and reveals phone
    secret_note = "ALPHA_SECRET_NOTE_98765"
    secret_reason = "ALPHA_AUDIT_REASON_54321"
    assert (
        client.post(
            "/api/notes/hsk1-01", headers=headers_a, json={"note": secret_note}
        ).status_code
        == 200
    )
    assert (
        client.post("/api/srs/enroll", headers=headers_a, json={"vocab_id": "hsk1-01"}).status_code
        == 201
    )
    assert (
        client.post("/api/srs/enroll", headers=headers_a, json={"vocab_id": "hsk2-01"}).status_code
        == 201
    )
    assert (
        client.post(
            "/api/privacy/reveal-phone", headers=headers_a, json={"reason": secret_reason}
        ).status_code
        == 200
    )

    # User B must see 0 of User A's notes in vocab listing
    b_vocab = client.get("/api/curriculum/vocab", headers=headers_b)
    assert b_vocab.status_code == 200
    assert all(item["note"] == "" for item in b_vocab.json()["items"])
    assert all(item["in_srs"] is False for item in b_vocab.json()["items"])

    # User B must see 0 of User A's SRS cards (even when trying query param tampering)
    b_due = client.get(
        f"/api/srs/due?user_id={user_a['user']['id']}",
        headers=headers_b,
    )
    assert b_due.status_code == 200
    assert b_due.json()["due_count"] == 0
    assert b_due.json()["cards"] == []

    # User B's export must contain ZERO data belonging to User A
    b_export_resp = client.get(
        f"/api/privacy/export?user_id={user_a['user']['id']}",
        headers=headers_b,
    )
    assert b_export_resp.status_code == 200
    b_export = b_export_resp.json()
    assert b_export["profile"]["id"] == user_b["user"]["id"]
    assert b_export["srs_cards"] == []
    assert b_export["notes"] == []
    assert b_export["pii_audit"] == []

    serialized_b_export = json.dumps(b_export, ensure_ascii=False)
    for forbidden_leak in (
        user_a["user"]["id"],
        user_a["user"]["email"],
        secret_note,
        secret_reason,
        "0988111222",
        "0988***222",
    ):
        assert forbidden_leak not in serialized_b_export, (
            f"IDOR data leak: User A value {forbidden_leak!r} appeared in User B export!"
        )

    # User B trying to overwrite User A's note by injecting user_id in body MUST only write to B
    client.post(
        "/api/notes/hsk1-01",
        headers=headers_b,
        json={"note": "Beta own note", "user_id": user_a["user"]["id"]},
    )
    a_vocab_check = client.get("/api/curriculum/vocab?level=1", headers=headers_a).json()
    a_item = next(i for i in a_vocab_check["items"] if i["id"] == "hsk1-01")
    assert a_item["note"] == secret_note


# ===========================================================================
# 9. SQL Injection Resilience
# ===========================================================================


def test_sql_injection_resilience(client: TestClient) -> None:
    sqli_queries = [
        "' OR 1=1 --",
        "'; DROP TABLE users; --",
        "' UNION SELECT id, email, password_hash, password_salt FROM users --",
    ]
    for payload in sqli_queries:
        resp = client.get("/api/curriculum/vocab", params={"q": payload})
        assert resp.status_code == 200
        assert resp.json()["total"] == 0

    # SQLi on login endpoint MUST fail safely with 401 and never bypass auth
    for bad_email in ("' OR '1'='1' --", "admin@example.com' OR '1'='1"):
        resp = client.post(
            "/api/auth/login",
            json={"email": bad_email, "password": "' OR '1'='1"},
        )
        assert resp.status_code == 401

    # Verify DB tables remain intact after SQLi attempts
    health = client.get("/api/health")
    assert health.status_code == 200
    demo = client.post("/api/auth/demo", json={})
    assert demo.status_code == 200


# ===========================================================================
# 10. GOTCHA-04 Payload Size (>1MB -> 413) & PDF/Multipart Block (415)
# ===========================================================================


def test_gotcha04_payload_limit_and_pdf_block(client: TestClient) -> None:
    # Oversized payload (> 1MB) -> HTTP 413
    oversized_text = "a" * (MAX_BODY_BYTES + 128)
    raw_body = json.dumps({"text": oversized_text}).encode("utf-8")
    assert len(raw_body) > MAX_BODY_BYTES

    resp_413 = client.post(
        "/api/pinyin/convert",
        content=raw_body,
        headers={"Content-Type": "application/json"},
    )
    assert resp_413.status_code == 413
    data_413 = resp_413.json()
    assert data_413["code"] == "PAYLOAD_TOO_LARGE"
    assert data_413["max_bytes"] == MAX_BODY_BYTES

    # Streamed/chunked oversized payload without Content-Length -> HTTP 413
    def _chunk_stream():
        chunk = b"x" * 65536
        for _ in range(18):  # 18 * 64KB = 1.15MB > 1MB
            yield chunk

    resp_stream_413 = client.post(
        "/api/pinyin/convert",
        content=_chunk_stream(),
        headers={"Content-Type": "application/json"},
    )
    assert resp_stream_413.status_code == 413
    assert resp_stream_413.json()["code"] == "PAYLOAD_TOO_LARGE"

    # Raw PDF upload -> HTTP 415
    resp_pdf = client.post(
        "/api/pinyin/convert",
        content=b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF",
        headers={"Content-Type": "application/pdf"},
    )
    assert resp_pdf.status_code == 415
    assert resp_pdf.json()["code"] == "UNSUPPORTED_MEDIA_TYPE"

    # Multipart upload -> HTTP 415
    resp_multi = client.post(
        "/api/pinyin/convert",
        content=b"--boundary\r\nContent-Disposition: form-data; name=\"f\"\r\n\r\nhi\r\n--boundary--",
        headers={"Content-Type": "multipart/form-data; boundary=boundary"},
    )
    assert resp_multi.status_code == 415
    assert resp_multi.json()["code"] == "UNSUPPORTED_MEDIA_TYPE"


# ===========================================================================
# 11. Privacy Center (NĐ 13/2023): Reveal Audit, Safe Export & Atomic Delete
# ===========================================================================


def test_privacy_center_reveal_export_and_atomic_delete(
    client: TestClient,
    temp_db_path: Path,
) -> None:
    raw_phone = "+84 (0) 909.888.777"
    reg = _register_user(
        client,
        email="privacy.full@example.com",
        password="PrivacyPassword123!",
        display_name="Người Dùng NĐ13",
        phone=raw_phone,
    )
    token = reg["token"]
    user_id = reg["user"]["id"]
    headers = _auth_header(token)

    # Seed notes, SRS, review, and quiz for full export & erasure check
    assert (
        client.post(
            "/api/notes/hsk1-02", headers=headers, json={"note": "Ghi chú cá nhân NĐ13"}
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/srs/review", headers=headers, json={"vocab_id": "hsk1-02", "quality": 4}
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/quiz/submit",
            headers=headers,
            json={
                "level": 1,
                "answers": [{"question_id": "quiz-hsk1-01", "selected_index": 0}],
            },
        ).status_code
        == 200
    )

    # Short reason rejected
    assert (
        client.post("/api/privacy/reveal-phone", headers=headers, json={"reason": "ab"}).status_code
        == 400
    )

    # Valid phone reveal -> returns full phone & records pii_audit
    rev = client.post(
        "/api/privacy/reveal-phone",
        headers=headers,
        json={"reason": "Xác minh số điện thoại nhận thông báo"},
    )
    assert rev.status_code == 200
    rev_data = rev.json()
    assert rev_data["phone"] == raw_phone
    assert rev_data["phone_masked"] == "0909***777"
    assert rev_data["audit_id"].startswith("aud_")
    assert rev_data["recorded_at"].endswith("Z")

    # User without phone -> 404 NO_PHONE_ON_FILE
    no_phone_reg = _register_user(
        client, email="nophone.user@example.com", phone=None
    )
    no_phone_rev = client.post(
        "/api/privacy/reveal-phone",
        headers=_auth_header(no_phone_reg["token"]),
        json={"reason": "Kiểm tra không có SĐT"},
    )
    assert no_phone_rev.status_code == 404
    assert no_phone_rev.json()["code"] == "NO_PHONE_ON_FILE"

    # Portable JSON export -> includes notes/srs/quiz/pii_audit; excludes secrets/tokens
    exp_resp = client.get("/api/privacy/export", headers=headers)
    assert exp_resp.status_code == 200
    exp = exp_resp.json()
    assert exp["schema_version"] == "1.0"
    assert exp["profile"]["id"] == user_id
    assert exp["profile"]["phone_masked"] == "0909***777"
    assert len(exp["notes"]) == 1
    assert len(exp["srs_cards"]) >= 1
    assert len(exp["quiz_history"]) == 1
    assert len(exp["pii_audit"]) == 1
    assert exp["pii_audit"][0]["audit_id"] == rev_data["audit_id"]
    assert exp["pii_audit"][0]["action"] == "reveal_phone"

    exp_dump = json.dumps(exp, ensure_ascii=False)
    assert "password_hash" not in exp_dump
    assert "password_salt" not in exp_dump
    assert token not in exp_dump
    assert raw_phone not in exp_dump

    # Atomic account deletion -> revokes token and erases all 7 tables
    del_resp = client.delete("/api/privacy/account", headers=headers)
    assert del_resp.status_code == 200
    del_data = del_resp.json()
    assert del_data["deleted"] is True
    assert del_data["user_id"] == user_id
    assert del_data["deleted_at"].endswith("Z")

    # Subsequent /api/auth/me MUST return 401
    assert client.get("/api/auth/me", headers=headers).status_code == 401

    # Subsequent login with deleted credentials MUST return 401
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "privacy.full@example.com", "password": "PrivacyPassword123!"},
        ).status_code
        == 401
    )

    # Confirm 0 residual rows in SQLite across all 7 tables
    conn = sqlite3.connect(str(temp_db_path))
    try:
        for table, col in (
            ("users", "id"),
            ("sessions", "user_id"),
            ("srs_cards", "user_id"),
            ("review_logs", "user_id"),
            ("learner_notes", "user_id"),
            ("quiz_attempts", "user_id"),
            ("pii_audit", "user_id"),
        ):
            cnt = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {col} = ?", (user_id,)).fetchone()[0]
            assert cnt == 0, f"Residual row(s) found in {table} after atomic delete: {cnt}"
    finally:
        conn.close()
