"""HSK 1-6 Mock Exam Engine & 0-Token Curriculum Content Validator (ADLC 2.1 Prod Pilot).

Implements Move-37 winning architecture:
  - Server-authoritative exam deadline (anti-cheat against client clock tampering)
  - Idempotent batch checkpoint saves (checkpoint_seq monotonic guard -> zero duplicate write storm)
  - Strict per-user scoping (zero IDOR across examinees)
  - GOTCHA-XSS-CV sanitization on free-text Writing responses
  - 0-token Anti-Hallucination Content Validator for VOCAB_DATA & QUIZ_DATA (Unicode NFC Pinyin + schema integrity)
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, ClassVar

from src.server.curriculum_data import QUIZ_DATA, VOCAB_BY_ID, VOCAB_DATA
from src.server.db_adapter import (
    DualConnection,
    get_database_url,
    is_auto_init_schema_enabled,
    open_managed_connection,
)
from src.server.hsk_core import to_tone_marks, utc_now_iso
from src.server.security import generate_id, sanitize_text

_EXAM_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS exam_sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    hsk_level INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'IN_PROGRESS',
    started_at TEXT NOT NULL,
    deadline_at TEXT NOT NULL,
    submitted_at TEXT,
    last_checkpoint_seq INTEGER NOT NULL DEFAULT 0,
    questions_json TEXT NOT NULL,
    answers_json TEXT NOT NULL DEFAULT '{}',
    score_total INTEGER,
    passed INTEGER,
    breakdown_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_exam_user_status ON exam_sessions(user_id, status, started_at);
"""


def validate_hsk_curriculum_dataset() -> dict[str, Any]:
    """0-token Anti-Hallucination Validator auditing VOCAB_DATA and QUIZ_DATA integrity."""
    errors: list[dict[str, str]] = []
    seen_vocab_ids: set[str] = set()
    pinyin_mismatches: list[dict[str, str]] = []

    for item in VOCAB_DATA:
        vid = str(item.get("id", ""))
        if not vid or vid in seen_vocab_ids:
            errors.append({"id": vid, "issue": "duplicate_or_empty_vocab_id"})
        seen_vocab_ids.add(vid)

        level = item.get("hsk_level")
        if level not in (1, 2, 3, 4, 5, 6):
            errors.append({"id": vid, "issue": f"invalid_hsk_level:{level}"})

        pinyin = str(item.get("pinyin", ""))
        pinyin_num = str(item.get("pinyin_numbered", ""))
        if pinyin != unicodedata.normalize("NFC", pinyin):
            errors.append({"id": vid, "issue": "pinyin_not_nfc"})

        expected_pinyin = to_tone_marks(pinyin_num)
        if expected_pinyin.lower() != pinyin.lower():
            pinyin_mismatches.append(
                {
                    "id": vid,
                    "pinyin_numbered": pinyin_num,
                    "stored_pinyin": pinyin,
                    "computed_pinyin": expected_pinyin,
                }
            )

    seen_quiz_ids: set[str] = set()
    for q in QUIZ_DATA:
        qid = str(q.get("id", ""))
        if not qid or qid in seen_quiz_ids:
            errors.append({"id": qid, "issue": "duplicate_or_empty_quiz_id"})
        seen_quiz_ids.add(qid)

        if q.get("vocab_id") not in VOCAB_BY_ID:
            errors.append({"id": qid, "issue": f"orphan_vocab_ref:{q.get('vocab_id')}"})
        opts = q.get("options") or []
        ans_idx = q.get("correct_index")
        if len(opts) != 4 or not isinstance(ans_idx, int) or not (0 <= ans_idx < len(opts)):
            errors.append({"id": qid, "issue": "invalid_options_or_correct_index"})

    return {
        "vocab_checked": len(VOCAB_DATA),
        "quiz_checked": len(QUIZ_DATA),
        "hard_errors_count": len(errors),
        "hard_errors": errors,
        "pinyin_mismatches_count": len(pinyin_mismatches),
        "pinyin_mismatches": pinyin_mismatches[:10],
        "valid": len(errors) == 0,
    }


class MockExamEngine:
    """Timed HSK 1-6 Mock Exam Engine with Move-37 idempotent checkpointing and zero-IDOR enforcement."""

    _initialized_exam_targets: ClassVar[set[str]] = set()

    def __init__(self, db_path: Path | None = None, *, database_url: str | None = None):
        self.db_path = db_path
        self.database_url = database_url if database_url is not None else (None if db_path is not None else get_database_url())

        if self.database_url is not None:
            cache_key = f"pg:{self.database_url}"
            if is_auto_init_schema_enabled() and cache_key not in self._initialized_exam_targets:
                with self._connect() as conn:
                    conn.executescript(_EXAM_SCHEMA_SQL)
                self._initialized_exam_targets.add(cache_key)
        else:
            if self.db_path is not None:
                self.db_path.parent.mkdir(parents=True, exist_ok=True)
            if is_auto_init_schema_enabled():
                with self._connect() as conn:
                    conn.executescript(_EXAM_SCHEMA_SQL)

    @classmethod
    def reset_schema_cache(cls) -> None:
        cls._initialized_exam_targets.clear()

    @contextmanager
    def _connect(self) -> Generator[DualConnection, None, None]:
        with open_managed_connection(db_path=self.db_path, database_url=self.database_url) as conn:
            yield conn

    def _build_exam_questions(self, hsk_level: int) -> list[dict[str, Any]]:
        level_quiz = [q for q in QUIZ_DATA if q["hsk_level"] == hsk_level]
        level_vocab = [v for v in VOCAB_DATA if v["hsk_level"] == hsk_level]
        questions: list[dict[str, Any]] = []

        # Section 1: Listening (simulated audio prompt using pre-cached vocab pinyin/hanzi)
        for idx, q in enumerate(level_quiz[:2], start=1):
            questions.append(
                {
                    "qid": f"L{idx}-{q['id']}",
                    "section": "listening",
                    "vocab_id": q["vocab_id"],
                    "prompt": q["prompt_vi"],
                    "options": q["options"],
                    "answer_index": q["correct_index"],
                    "points": 50,
                }
            )
        # Section 2: Reading comprehension
        for idx, q in enumerate(level_quiz[2:5], start=1):
            questions.append(
                {
                    "qid": f"R{idx}-{q['id']}",
                    "section": "reading",
                    "vocab_id": q["vocab_id"],
                    "prompt": q["prompt_vi"],
                    "options": q["options"],
                    "answer_index": q["correct_index"],
                    "points": 40,
                }
            )
        # Section 3: Writing (construct sentence containing target Hanzi)
        if level_vocab:
            target = level_vocab[0]
            questions.append(
                {
                    "qid": f"W1-{target['id']}",
                    "section": "writing",
                    "vocab_id": target["id"],
                    "prompt": f"Đặt 1 câu tiếng Trung sử dụng từ '{target['hanzi']}' ({target['pinyin']}).",
                    "required_hanzi": target["hanzi"],
                    "points": 80,
                }
            )
        return questions

    def start_exam(
        self,
        *,
        user_id: str,
        hsk_level: int,
        duration_sec: int = 2400,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        if hsk_level not in (1, 2, 3, 4, 5, 6):
            raise ValueError("hsk_level must be 1..6")
        start_dt = (now or datetime.now(UTC)).astimezone(UTC)
        deadline_dt = start_dt + timedelta(seconds=duration_sec)
        session_id = generate_id("exam")
        questions = self._build_exam_questions(hsk_level)

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO exam_sessions (
                    id, user_id, hsk_level, status, started_at, deadline_at, questions_json
                ) VALUES (?, ?, ?, 'IN_PROGRESS', ?, ?, ?)
                """,
                (
                    session_id,
                    user_id,
                    hsk_level,
                    utc_now_iso(start_dt),
                    utc_now_iso(deadline_dt),
                    json.dumps(questions, ensure_ascii=False),
                ),
            )

        # Strip answer_index before returning to client
        public_questions = [
            {k: v for k, v in q.items() if k != "answer_index"} for q in questions
        ]
        return {
            "session_id": session_id,
            "hsk_level": hsk_level,
            "status": "IN_PROGRESS",
            "started_at": utc_now_iso(start_dt),
            "deadline_at": utc_now_iso(deadline_dt),
            "questions": public_questions,
        }

    def save_checkpoint(
        self,
        *,
        user_id: str,
        session_id: str,
        checkpoint_seq: int,
        answers: dict[str, Any],
        now: datetime | None = None,
    ) -> dict[str, Any]:
        check_dt = (now or datetime.now(UTC)).astimezone(UTC)
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM exam_sessions WHERE id = ?", (session_id,)).fetchone()
            if not row:
                raise LookupError("EXAM_NOT_FOUND")
            if row["user_id"] != user_id:
                raise PermissionError("FORBIDDEN_CROSS_USER_EXAM")
            if row["status"] != "IN_PROGRESS":
                raise ValueError("EXAM_ALREADY_SUBMITTED")

            deadline_dt = datetime.fromisoformat(row["deadline_at"])
            if check_dt > deadline_dt:
                raise ValueError("EXAM_DEADLINE_EXPIRED")

            # Move 37 Idempotency Guard: ignore duplicate or out-of-order stale batch checkpoints
            if checkpoint_seq <= int(row["last_checkpoint_seq"]):
                return {
                    "session_id": session_id,
                    "applied": False,
                    "idempotent_skip": True,
                    "last_checkpoint_seq": int(row["last_checkpoint_seq"]),
                }

            merged = json.loads(row["answers_json"])
            for qid, raw_val in answers.items():
                if isinstance(raw_val, str):
                    merged[qid] = sanitize_text(raw_val, max_len=500)
                elif isinstance(raw_val, int) and not isinstance(raw_val, bool):
                    merged[qid] = raw_val

            conn.execute(
                """
                UPDATE exam_sessions
                SET answers_json = ?, last_checkpoint_seq = ?
                WHERE id = ? AND user_id = ?
                """,
                (json.dumps(merged, ensure_ascii=False), checkpoint_seq, session_id, user_id),
            )
            return {
                "session_id": session_id,
                "applied": True,
                "idempotent_skip": False,
                "last_checkpoint_seq": checkpoint_seq,
                "saved_answers_count": len(merged),
            }

    def submit_exam(
        self,
        *,
        user_id: str,
        session_id: str,
        final_answers: dict[str, Any] | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        submit_dt = (now or datetime.now(UTC)).astimezone(UTC)
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM exam_sessions WHERE id = ?", (session_id,)).fetchone()
            if not row:
                raise LookupError("EXAM_NOT_FOUND")
            if row["user_id"] != user_id:
                raise PermissionError("FORBIDDEN_CROSS_USER_EXAM")

            deadline_dt = datetime.fromisoformat(row["deadline_at"])
            # Allow 5-second network grace on final submit; reject tampered late submissions
            if submit_dt > deadline_dt + timedelta(seconds=5):
                raise ValueError("EXAM_DEADLINE_EXPIRED")

            answers = json.loads(row["answers_json"])
            if final_answers:
                for qid, raw_val in final_answers.items():
                    if isinstance(raw_val, str):
                        answers[qid] = sanitize_text(raw_val, max_len=500)
                    elif isinstance(raw_val, int) and not isinstance(raw_val, bool):
                        answers[qid] = raw_val

            questions = json.loads(row["questions_json"])
            section_earned = {"listening": 0, "reading": 0, "writing": 0}
            section_max = {"listening": 0, "reading": 0, "writing": 0}
            weak_vocab_ids: list[str] = []

            for q in questions:
                sec = q["section"]
                pts = int(q["points"])
                section_max[sec] += pts
                ans = answers.get(q["qid"])

                if sec in ("listening", "reading"):
                    if isinstance(ans, int) and ans == q["answer_index"]:
                        section_earned[sec] += pts
                    else:
                        weak_vocab_ids.append(q["vocab_id"])
                elif sec == "writing":
                    req_hanzi = q.get("required_hanzi", "")
                    if isinstance(ans, str) and req_hanzi and req_hanzi in ans and len(ans) >= len(req_hanzi) + 2:
                        section_earned[sec] += pts
                    else:
                        weak_vocab_ids.append(q["vocab_id"])

            total_max = sum(section_max.values()) or 1
            total_earned = sum(section_earned.values())
            # Scale to standard HSK 300-point scale (pass >= 180)
            score_300 = round((total_earned / total_max) * 300)
            passed = score_300 >= 180

            breakdown = {
                sec: round((section_earned[sec] / section_max[sec]) * 100.0, 1) if section_max[sec] else 0.0
                for sec in ("listening", "reading", "writing")
            }
            weak_skills = [sec for sec, pct in breakdown.items() if pct < 60.0]

            conn.execute(
                """
                UPDATE exam_sessions
                SET status = 'SUBMITTED', submitted_at = ?, answers_json = ?,
                    score_total = ?, passed = ?, breakdown_json = ?
                WHERE id = ? AND user_id = ?
                """,
                (
                    utc_now_iso(submit_dt),
                    json.dumps(answers, ensure_ascii=False),
                    score_300,
                    1 if passed else 0,
                    json.dumps(breakdown),
                    session_id,
                    user_id,
                ),
            )
            unique_weak_ids = list(dict.fromkeys(weak_vocab_ids))
            recommended_srs_items = [
                {
                    "vocab_id": vid,
                    "hanzi": VOCAB_BY_ID[vid]["hanzi"],
                    "pinyin": VOCAB_BY_ID[vid]["pinyin"],
                    "meaning_vi": VOCAB_BY_ID[vid]["meaning_vi"],
                    "hsk_level": VOCAB_BY_ID[vid]["hsk_level"],
                }
                for vid in unique_weak_ids
                if vid in VOCAB_BY_ID
            ]

            return {
                "session_id": session_id,
                "status": "SUBMITTED",
                "score_total": score_300,
                "passed": passed,
                "skill_breakdown_pct": breakdown,
                "weak_skills": weak_skills,
                "recommended_srs_vocab_ids": unique_weak_ids,
                "recommended_srs_items": recommended_srs_items,
                "sanitized_answers": answers,
            }

    def list_user_exam_history(self, *, user_id: str, limit: int = 20) -> list[dict[str, Any]]:
        """Return Mock Exam sessions strictly scoped to user_id (zero IDOR, newest first)."""
        bounded = max(1, min(int(limit), 50))
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, hsk_level, status, started_at, deadline_at, submitted_at,
                       score_total, passed, breakdown_json
                FROM exam_sessions
                WHERE user_id = ?
                ORDER BY started_at DESC
                LIMIT ?
                """,
                (user_id, bounded),
            ).fetchall()

        history: list[dict[str, Any]] = []
        for row in rows:
            raw_breakdown = row["breakdown_json"]
            breakdown = json.loads(raw_breakdown) if raw_breakdown else None
            history.append(
                {
                    "session_id": row["id"],
                    "hsk_level": int(row["hsk_level"]),
                    "status": row["status"],
                    "started_at": row["started_at"],
                    "deadline_at": row["deadline_at"],
                    "submitted_at": row["submitted_at"],
                    "score_total": int(row["score_total"]) if row["score_total"] is not None else None,
                    "passed": bool(row["passed"]) if row["passed"] is not None else None,
                    "skill_breakdown_pct": breakdown,
                }
            )
        return history
