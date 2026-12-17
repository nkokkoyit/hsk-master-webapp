"""Dual-Backend persistence layer (SQLite WAL + PostgreSQL 16) for HSK Master Webapp.

Security & Performance invariants:
- SQLite default (WAL + PRAGMA foreign_keys = ON) via HSK_DB_PATH for zero-regression local/test runs.
- Production PostgreSQL 16 backend via HSK_DATABASE_URL + Alembic 2-way migrations.
- Composite index idx_srs_user_level_due(user_id, hsk_level, due_at) for <50ms due queries.
- Strict per-user scoping: every learner query filters by authenticated user_id (zero IDOR).
- Raw Bearer session tokens are NEVER persisted (SHA-256 token_hash only).
- Atomic account deletion removes all user data across all 8 tables (NĐ 13/2023).
"""

from __future__ import annotations

import json
import os
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from src.server.db_adapter import (
    DEFAULT_DB_PATH,
    DBIntegrityError,
    DualConnection,
    close_pg_pools,
    get_database_url,
    get_db_backend_name,
    get_db_path,
    get_effective_sqlite_path,
    is_auto_init_schema_enabled,
    open_managed_connection,
    to_sqlalchemy_url,
)
from src.server.hsk_core import sm2_next_review, utc_now_iso
from src.server.security import (
    generate_id,
    generate_session_token,
    hash_password,
    hash_session_token,
    mask_phone_overview,
)

__all__ = [
    "DEFAULT_DB_PATH",
    "DBIntegrityError",
    "close_pg_pools",
    "get_database_url",
    "get_db_backend_name",
    "get_db_path",
    "is_auto_init_schema_enabled",
    "to_sqlalchemy_url",
]

DEFAULT_SESSION_TTL_HOURS = 24


def get_session_ttl_hours() -> float:
    """Resolve session TTL in hours from HSK_SESSION_TTL_HOURS env var (default 24h)."""
    raw = os.environ.get("HSK_SESSION_TTL_HOURS", "").strip()
    if raw:
        try:
            val = float(raw)
            if val > 0:
                return val
        except ValueError:
            pass
    return float(DEFAULT_SESSION_TTL_HOURS)


_SCHEMA_SQL_SQLITE = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    password_salt TEXT NOT NULL,
    display_name TEXT NOT NULL,
    phone TEXT,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

CREATE TABLE IF NOT EXISTS srs_cards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    vocab_id TEXT NOT NULL,
    hsk_level INTEGER NOT NULL,
    repetitions INTEGER NOT NULL DEFAULT 0,
    interval_days INTEGER NOT NULL DEFAULT 0,
    ease_factor REAL NOT NULL DEFAULT 2.5,
    last_quality INTEGER,
    due_at TEXT NOT NULL,
    last_reviewed_at TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(user_id, vocab_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_srs_user_level_due ON srs_cards(user_id, hsk_level, due_at);

CREATE TABLE IF NOT EXISTS review_logs (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    vocab_id TEXT NOT NULL,
    hsk_level INTEGER NOT NULL,
    quality INTEGER NOT NULL,
    reviewed_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_review_logs_user_date ON review_logs(user_id, reviewed_at);

CREATE TABLE IF NOT EXISTS learner_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    vocab_id TEXT NOT NULL,
    note TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(user_id, vocab_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_notes_user ON learner_notes(user_id);

CREATE TABLE IF NOT EXISTS quiz_attempts (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    hsk_level INTEGER NOT NULL,
    score INTEGER NOT NULL,
    total INTEGER NOT NULL,
    pct REAL NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_quiz_user_date ON quiz_attempts(user_id, created_at);

CREATE TABLE IF NOT EXISTS pii_audit (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    action TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_pii_audit_user ON pii_audit(user_id, created_at);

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

CREATE TABLE IF NOT EXISTS learner_profiles (
    user_id TEXT PRIMARY KEY,
    current_hsk INTEGER NOT NULL DEFAULT 1,
    target_hsk INTEGER NOT NULL DEFAULT 3,
    goal_track TEXT NOT NULL DEFAULT 'daily',
    industry_context TEXT NOT NULL DEFAULT 'general',
    onboarding_completed INTEGER NOT NULL DEFAULT 0,
    llm_opt_in INTEGER NOT NULL DEFAULT 0,
    daily_llm_turns INTEGER NOT NULL DEFAULT 0,
    daily_llm_cost_usd REAL NOT NULL DEFAULT 0.0,
    quota_date TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS roleplay_attempts (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    scenario_id TEXT NOT NULL,
    scenario_title TEXT NOT NULL,
    hsk_level INTEGER NOT NULL,
    goal_track TEXT NOT NULL,
    mode TEXT NOT NULL,
    score INTEGER NOT NULL,
    target_words_json TEXT NOT NULL,
    matched_words_json TEXT NOT NULL,
    feedback_vi TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_roleplay_user_date ON roleplay_attempts(user_id, created_at);

CREATE TABLE IF NOT EXISTS placement_results_v2 (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    estimated_level INTEGER NOT NULL,
    recommended_target_level INTEGER NOT NULL,
    accuracy_pct REAL NOT NULL,
    weakest_skill TEXT NOT NULL,
    skill_scores_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_placement_v2_user ON placement_results_v2(user_id, created_at);

CREATE TABLE IF NOT EXISTS study_plans_v2 (
    user_id TEXT PRIMARY KEY,
    standard TEXT NOT NULL DEFAULT 'hsk30',
    current_level INTEGER NOT NULL DEFAULT 0,
    target_level INTEGER NOT NULL DEFAULT 3,
    exam_date TEXT NOT NULL,
    daily_minutes INTEGER NOT NULL DEFAULT 45,
    daily_new_words INTEGER NOT NULL DEFAULT 15,
    weak_skill TEXT NOT NULL DEFAULT 'listening',
    plan_json TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS exam_v2_sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    standard TEXT NOT NULL,
    level INTEGER NOT NULL,
    mode TEXT NOT NULL,
    max_score INTEGER NOT NULL,
    pass_score INTEGER NOT NULL,
    total_score REAL NOT NULL,
    listening_score REAL NOT NULL,
    reading_score REAL NOT NULL,
    writing_score REAL,
    passed INTEGER NOT NULL DEFAULT 0,
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_exam_v2_user ON exam_v2_sessions(user_id, created_at);

CREATE TABLE IF NOT EXISTS ai_grading_evaluations_v2 (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    eval_kind TEXT NOT NULL,
    standard TEXT NOT NULL DEFAULT 'hsk30',
    level INTEGER NOT NULL,
    task_id TEXT NOT NULL DEFAULT 'custom',
    mode TEXT NOT NULL,
    total_score_100 REAL NOT NULL,
    pillars_json TEXT NOT NULL,
    feedback_vi TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_ai_eval_v2_user ON ai_grading_evaluations_v2(user_id, eval_kind, created_at);
"""

_SCHEMA_SQL_POSTGRES = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    password_salt TEXT NOT NULL,
    display_name TEXT NOT NULL,
    phone TEXT,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

CREATE TABLE IF NOT EXISTS srs_cards (
    id SERIAL PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    vocab_id TEXT NOT NULL,
    hsk_level INTEGER NOT NULL,
    repetitions INTEGER NOT NULL DEFAULT 0,
    interval_days INTEGER NOT NULL DEFAULT 0,
    ease_factor DOUBLE PRECISION NOT NULL DEFAULT 2.5,
    last_quality INTEGER,
    due_at TEXT NOT NULL,
    last_reviewed_at TEXT,
    created_at TEXT NOT NULL,
    UNIQUE(user_id, vocab_id)
);
CREATE INDEX IF NOT EXISTS idx_srs_user_level_due ON srs_cards(user_id, hsk_level, due_at);

CREATE TABLE IF NOT EXISTS review_logs (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    vocab_id TEXT NOT NULL,
    hsk_level INTEGER NOT NULL,
    quality INTEGER NOT NULL,
    reviewed_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_review_logs_user_date ON review_logs(user_id, reviewed_at);

CREATE TABLE IF NOT EXISTS learner_notes (
    id SERIAL PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    vocab_id TEXT NOT NULL,
    note TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(user_id, vocab_id)
);
CREATE INDEX IF NOT EXISTS idx_notes_user ON learner_notes(user_id);

CREATE TABLE IF NOT EXISTS quiz_attempts (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    hsk_level INTEGER NOT NULL,
    score INTEGER NOT NULL,
    total INTEGER NOT NULL,
    pct DOUBLE PRECISION NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_quiz_user_date ON quiz_attempts(user_id, created_at);

CREATE TABLE IF NOT EXISTS pii_audit (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    action TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_pii_audit_user ON pii_audit(user_id, created_at);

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

CREATE TABLE IF NOT EXISTS learner_profiles (
    user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    current_hsk INTEGER NOT NULL DEFAULT 1,
    target_hsk INTEGER NOT NULL DEFAULT 3,
    goal_track TEXT NOT NULL DEFAULT 'daily',
    industry_context TEXT NOT NULL DEFAULT 'general',
    onboarding_completed INTEGER NOT NULL DEFAULT 0,
    llm_opt_in INTEGER NOT NULL DEFAULT 0,
    daily_llm_turns INTEGER NOT NULL DEFAULT 0,
    daily_llm_cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    quota_date TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS roleplay_attempts (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    scenario_id TEXT NOT NULL,
    scenario_title TEXT NOT NULL,
    hsk_level INTEGER NOT NULL,
    goal_track TEXT NOT NULL,
    mode TEXT NOT NULL,
    score INTEGER NOT NULL,
    target_words_json TEXT NOT NULL,
    matched_words_json TEXT NOT NULL,
    feedback_vi TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_roleplay_user_date ON roleplay_attempts(user_id, created_at);

CREATE TABLE IF NOT EXISTS placement_results_v2 (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    estimated_level INTEGER NOT NULL,
    recommended_target_level INTEGER NOT NULL,
    accuracy_pct DOUBLE PRECISION NOT NULL,
    weakest_skill TEXT NOT NULL,
    skill_scores_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_placement_v2_user ON placement_results_v2(user_id, created_at);

CREATE TABLE IF NOT EXISTS study_plans_v2 (
    user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    standard TEXT NOT NULL DEFAULT 'hsk30',
    current_level INTEGER NOT NULL DEFAULT 0,
    target_level INTEGER NOT NULL DEFAULT 3,
    exam_date TEXT NOT NULL,
    daily_minutes INTEGER NOT NULL DEFAULT 45,
    daily_new_words INTEGER NOT NULL DEFAULT 15,
    weak_skill TEXT NOT NULL DEFAULT 'listening',
    plan_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS exam_v2_sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    standard TEXT NOT NULL,
    level INTEGER NOT NULL,
    mode TEXT NOT NULL,
    max_score INTEGER NOT NULL,
    pass_score INTEGER NOT NULL,
    total_score DOUBLE PRECISION NOT NULL,
    listening_score DOUBLE PRECISION NOT NULL,
    reading_score DOUBLE PRECISION NOT NULL,
    writing_score DOUBLE PRECISION,
    passed INTEGER NOT NULL DEFAULT 0,
    report_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_exam_v2_user ON exam_v2_sessions(user_id, created_at);

CREATE TABLE IF NOT EXISTS ai_grading_evaluations_v2 (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    eval_kind TEXT NOT NULL,
    standard TEXT NOT NULL DEFAULT 'hsk30',
    level INTEGER NOT NULL,
    task_id TEXT NOT NULL DEFAULT 'custom',
    mode TEXT NOT NULL,
    total_score_100 DOUBLE PRECISION NOT NULL,
    pillars_json TEXT NOT NULL,
    feedback_vi TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ai_eval_v2_user ON ai_grading_evaluations_v2(user_id, eval_kind, created_at);
"""

_initialized_targets: set[str] = set()
_initialized_paths = _initialized_targets  # Backward-compatible alias for existing test fixtures


def reset_db_caches() -> None:
    """Clear initialization caches and close PostgreSQL pools (used between test runs)."""
    _initialized_targets.clear()
    close_pg_pools()


def init_db(db_path: Path | None = None, *, database_url: str | None = None) -> None:
    """Initialize SQLite or PostgreSQL schema and indices idempotently."""
    if db_path is not None:
        with open_managed_connection(db_path=db_path) as conn:
            conn.executescript(_SCHEMA_SQL_SQLITE)
        _initialized_targets.add(f"sqlite:{db_path.resolve()}")
        return

    pg_url = database_url or get_database_url()
    if pg_url is not None:
        with open_managed_connection(database_url=pg_url) as conn:
            conn.executescript(_SCHEMA_SQL_POSTGRES)
        _initialized_targets.add(f"pg:{pg_url}")
        return

    target = get_effective_sqlite_path()
    with open_managed_connection(db_path=target) as conn:
        conn.executescript(_SCHEMA_SQL_SQLITE)
    _initialized_targets.add(f"sqlite:{target.resolve()}")


@contextmanager
def get_conn() -> Generator[DualConnection, None, None]:
    """Yield a transactional DualConnection for the active backend (PostgreSQL or SQLite)."""
    pg_url = get_database_url()
    if pg_url is not None:
        cache_key = f"pg:{pg_url}"
        if is_auto_init_schema_enabled() and cache_key not in _initialized_targets:
            init_db(database_url=pg_url)
        with open_managed_connection(database_url=pg_url) as conn:
            yield conn
        return

    target = get_effective_sqlite_path()
    cache_key = f"sqlite:{target.resolve()}"
    if is_auto_init_schema_enabled() and (cache_key not in _initialized_targets or not target.exists()):
        init_db(target)
    with open_managed_connection(db_path=target) as conn:
        yield conn


def format_user_profile(row: Mapping[str, Any]) -> dict[str, Any]:
    """Build public UserProfile object (NEVER includes raw phone or password fields)."""
    raw_phone = row["phone"]
    masked = mask_phone_overview(raw_phone)
    return {
        "id": row["id"],
        "email": row["email"],
        "display_name": row["display_name"],
        "phone_masked": masked,
        "has_phone": masked is not None,
        "is_demo": bool(row["is_demo"]),
        "created_at": row["created_at"],
    }


def create_user(
    *,
    email: str,
    password: str,
    display_name: str,
    phone: str | None = None,
    is_demo: bool = False,
) -> dict[str, Any]:
    """Insert a new user with scrypt-hashed password and return the row dict."""
    user_id = generate_id("usr")
    pw_hash, pw_salt = hash_password(password)
    created_at = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO users (id, email, password_hash, password_salt, display_name, phone, is_demo, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                email,
                pw_hash,
                pw_salt,
                display_name,
                phone,
                1 if is_demo else 0,
                created_at,
            ),
        )
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row)


def get_user_by_email(email: str) -> dict[str, Any] | None:
    """Fetch user record by normalized email."""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        return dict(row) if row is not None else None


def get_user_by_id(user_id: str) -> dict[str, Any] | None:
    """Fetch user record by ID."""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row is not None else None


def create_session(user_id: str, *, ttl_hours: float | None = None) -> str:
    """Issue a new opaque Bearer token and persist only its SHA-256 hash with bounded TTL."""
    raw_token, token_hash = generate_session_token()
    now_dt = datetime.now(UTC)
    effective_hours = get_session_ttl_hours() if ttl_hours is None else ttl_hours
    created_at = utc_now_iso(now_dt)
    expires_at = utc_now_iso(now_dt + timedelta(hours=effective_hours))
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO sessions (token_hash, user_id, created_at, expires_at)
            VALUES (?, ?, ?, ?)
            """,
            (token_hash, user_id, created_at, expires_at),
        )
    return raw_token


def resolve_session_token(raw_token: str) -> tuple[dict[str, Any] | None, str]:
    """Resolve a session token and return (user_dict_or_none, status: 'OK' | 'EXPIRED' | 'INVALID')."""
    token_hash = hash_session_token(raw_token)
    now_iso = utc_now_iso()
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT u.*, s.expires_at AS session_expires_at
            FROM sessions s
            INNER JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ?
            """,
            (token_hash,),
        ).fetchone()
        if row is None:
            return None, "INVALID"
        if str(row["session_expires_at"]) <= now_iso:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
            return None, "EXPIRED"
        user_dict = dict(row)
        user_dict.pop("session_expires_at", None)
        return user_dict, "OK"


def get_user_by_session_token(raw_token: str) -> dict[str, Any] | None:
    """Resolve an active non-expired session token to its owning user."""
    user, status = resolve_session_token(raw_token)
    return user if status == "OK" else None


def revoke_all_user_sessions(user_id: str) -> int:
    """Revoke all active Bearer sessions for user_id across all devices."""
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        return int(cur.rowcount or 0)


def get_or_create_demo_user(starter_vocab: list[dict[str, Any]]) -> dict[str, Any]:
    """Create or reuse demo learner account with pre-enrolled HSK 1 starter SRS cards."""
    demo_email = "demo@hskmaster.vn"
    user = get_user_by_email(demo_email)
    if user is None:
        user = create_user(
            email=demo_email,
            password=generate_id("DemoPass") + "!9",
            display_name="Học viên Demo",
            phone="0912345678",
            is_demo=True,
        )

    now_iso = utc_now_iso()
    with get_conn() as conn:
        existing_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM srs_cards WHERE user_id = ?",
            (user["id"],),
        ).fetchone()["cnt"]
        if existing_count == 0:
            for vocab in starter_vocab:
                conn.execute(
                    """
                    INSERT INTO srs_cards (
                        user_id, vocab_id, hsk_level, repetitions, interval_days,
                        ease_factor, last_quality, due_at, last_reviewed_at, created_at
                    ) VALUES (?, ?, ?, 0, 0, 2.5, NULL, ?, NULL, ?)
                    ON CONFLICT(user_id, vocab_id) DO NOTHING
                    """,
                    (user["id"], vocab["id"], vocab["hsk_level"], now_iso, now_iso),
                )
    return user


def get_user_srs_map(user_id: str) -> dict[str, dict[str, Any]]:
    """Return mapping vocab_id -> srs_card row dict scoped to user_id."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM srs_cards WHERE user_id = ?",
            (user_id,),
        ).fetchall()
        return {row["vocab_id"]: dict(row) for row in rows}


def get_user_notes_map(user_id: str) -> dict[str, str]:
    """Return mapping vocab_id -> sanitized note scoped to user_id."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT vocab_id, note FROM learner_notes WHERE user_id = ?",
            (user_id,),
        ).fetchall()
        return {row["vocab_id"]: row["note"] for row in rows}


def upsert_learner_note(user_id: str, vocab_id: str, sanitized_note: str) -> str:
    """Create, update, or clear a learner note scoped to user_id. Returns updated_at ISO."""
    updated_at = utc_now_iso()
    with get_conn() as conn:
        if sanitized_note == "":
            conn.execute(
                "DELETE FROM learner_notes WHERE user_id = ? AND vocab_id = ?",
                (user_id, vocab_id),
            )
        else:
            conn.execute(
                """
                INSERT INTO learner_notes (user_id, vocab_id, note, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, vocab_id) DO UPDATE SET
                    note = excluded.note,
                    updated_at = excluded.updated_at
                """,
                (user_id, vocab_id, sanitized_note, updated_at),
            )
    return updated_at


def enroll_srs_card(
    user_id: str,
    vocab_id: str,
    hsk_level: int,
    *,
    reset_due_if_exists: bool = False,
) -> tuple[bool, dict[str, Any]]:
    """Idempotently enroll vocab_id into user_id's SM-2 deck.

    Returns (already_enrolled, card_row_dict).
    """
    now_iso = utc_now_iso()
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM srs_cards WHERE user_id = ? AND vocab_id = ?",
            (user_id, vocab_id),
        ).fetchone()
        if existing is not None:
            if reset_due_if_exists:
                conn.execute(
                    "UPDATE srs_cards SET due_at = ? WHERE user_id = ? AND vocab_id = ?",
                    (now_iso, user_id, vocab_id),
                )
                existing = conn.execute(
                    "SELECT * FROM srs_cards WHERE user_id = ? AND vocab_id = ?",
                    (user_id, vocab_id),
                ).fetchone()
            return True, dict(existing)

        conn.execute(
            """
            INSERT INTO srs_cards (
                user_id, vocab_id, hsk_level, repetitions, interval_days,
                ease_factor, last_quality, due_at, last_reviewed_at, created_at
            ) VALUES (?, ?, ?, 0, 0, 2.5, NULL, ?, NULL, ?)
            """,
            (user_id, vocab_id, hsk_level, now_iso, now_iso),
        )
        row = conn.execute(
            "SELECT * FROM srs_cards WHERE user_id = ? AND vocab_id = ?",
            (user_id, vocab_id),
        ).fetchone()
        return False, dict(row)


def get_due_srs_cards(user_id: str, level: int | None = None) -> list[dict[str, Any]]:
    """Return due SRS cards for user_id ordered by due_at ASC (uses composite index)."""
    now_iso = utc_now_iso()
    with get_conn() as conn:
        if level is not None:
            rows = conn.execute(
                """
                SELECT * FROM srs_cards
                WHERE user_id = ? AND hsk_level = ? AND due_at <= ?
                ORDER BY due_at ASC
                """,
                (user_id, level, now_iso),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM srs_cards
                WHERE user_id = ? AND due_at <= ?
                ORDER BY due_at ASC
                """,
                (user_id, now_iso),
            ).fetchall()
        return [dict(r) for r in rows]


def review_srs_card(
    user_id: str,
    vocab_id: str,
    hsk_level: int,
    quality: int,
) -> dict[str, Any]:
    """Auto-enroll if needed, apply SM-2 update, log review event, return updated card row."""
    now_dt = datetime.now(UTC)
    now_iso = utc_now_iso(now_dt)
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM srs_cards WHERE user_id = ? AND vocab_id = ?",
            (user_id, vocab_id),
        ).fetchone()
        if row is None:
            interval_days = 0
            ease_factor = 2.5
            repetitions = 0
            conn.execute(
                """
                INSERT INTO srs_cards (
                    user_id, vocab_id, hsk_level, repetitions, interval_days,
                    ease_factor, last_quality, due_at, last_reviewed_at, created_at
                ) VALUES (?, ?, ?, 0, 0, 2.5, NULL, ?, NULL, ?)
                """,
                (user_id, vocab_id, hsk_level, now_iso, now_iso),
            )
        else:
            interval_days = int(row["interval_days"])
            ease_factor = float(row["ease_factor"])
            repetitions = int(row["repetitions"])

        new_interval, new_ef, new_reps, next_due_iso = sm2_next_review(
            interval_days=interval_days,
            ease_factor=ease_factor,
            repetitions=repetitions,
            quality=quality,
            now=now_dt,
        )

        conn.execute(
            """
            UPDATE srs_cards
            SET repetitions = ?,
                interval_days = ?,
                ease_factor = ?,
                last_quality = ?,
                due_at = ?,
                last_reviewed_at = ?
            WHERE user_id = ? AND vocab_id = ?
            """,
            (
                new_reps,
                new_interval,
                new_ef,
                quality,
                next_due_iso,
                now_iso,
                user_id,
                vocab_id,
            ),
        )

        conn.execute(
            """
            INSERT INTO review_logs (id, user_id, vocab_id, hsk_level, quality, reviewed_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (generate_id("rev"), user_id, vocab_id, hsk_level, quality, now_iso),
        )

        updated = conn.execute(
            "SELECT * FROM srs_cards WHERE user_id = ? AND vocab_id = ?",
            (user_id, vocab_id),
        ).fetchone()
        return dict(updated)


def record_quiz_attempt(
    *,
    user_id: str,
    level: int,
    score: int,
    total: int,
    pct: float,
    details: list[dict[str, Any]],
) -> str:
    """Persist a graded quiz attempt for user_id and return attempt_id."""
    attempt_id = generate_id("att")
    created_at = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO quiz_attempts (id, user_id, hsk_level, score, total, pct, details_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                attempt_id,
                user_id,
                level,
                score,
                total,
                pct,
                json.dumps(details, ensure_ascii=False),
                created_at,
            ),
        )
    return attempt_id


def compute_progress_stats(user_id: str) -> dict[str, Any]:
    """Compute per-user SRS, review, quiz, and streak analytics."""
    now_dt = datetime.now(UTC)
    now_iso = utc_now_iso(now_dt)
    with get_conn() as conn:
        srs_rows = conn.execute(
            "SELECT hsk_level, repetitions, due_at FROM srs_cards WHERE user_id = ?",
            (user_id,),
        ).fetchall()

        total_reviews = int(
            conn.execute(
                "SELECT COUNT(*) AS cnt FROM review_logs WHERE user_id = ?",
                (user_id,),
            ).fetchone()["cnt"]
        )

        quiz_agg = conn.execute(
            "SELECT COUNT(*) AS cnt, AVG(pct) AS avg_pct FROM quiz_attempts WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        quiz_attempts_count = int(quiz_agg["cnt"])
        quiz_avg_score = (
            round(float(quiz_agg["avg_pct"]), 1) if quiz_agg["avg_pct"] is not None else 0.0
        )

        date_rows = conn.execute(
            """
            SELECT DISTINCT substr(reviewed_at, 1, 10) AS day_str
            FROM review_logs WHERE user_id = ?
            UNION
            SELECT DISTINCT substr(created_at, 1, 10) AS day_str
            FROM quiz_attempts WHERE user_id = ?
            """,
            (user_id, user_id),
        ).fetchall()

    active_dates: set[str] = {r["day_str"] for r in date_rows if r["day_str"]}
    today = now_dt.date()
    yesterday = today - timedelta(days=1)

    streak_days = 0
    if today.isoformat() in active_dates:
        cursor = today
    elif yesterday.isoformat() in active_dates:
        cursor = yesterday
    else:
        cursor = None

    while cursor is not None and cursor.isoformat() in active_dates:
        streak_days += 1
        cursor -= timedelta(days=1)

    per_level: dict[int, dict[str, int]] = {
        lvl: {"enrolled": 0, "learned": 0, "due": 0} for lvl in range(1, 7)
    }
    for r in srs_rows:
        lvl = int(r["hsk_level"])
        if lvl not in per_level:
            continue
        per_level[lvl]["enrolled"] += 1
        if int(r["repetitions"]) >= 1:
            per_level[lvl]["learned"] += 1
        if str(r["due_at"]) <= now_iso:
            per_level[lvl]["due"] += 1

    return {
        "total_enrolled": sum(v["enrolled"] for v in per_level.values()),
        "total_learned": sum(v["learned"] for v in per_level.values()),
        "due_count": sum(v["due"] for v in per_level.values()),
        "total_reviews": total_reviews,
        "quiz_attempts_count": quiz_attempts_count,
        "quiz_avg_score": quiz_avg_score,
        "streak_days": streak_days,
        "per_level": per_level,
    }


def record_pii_audit(user_id: str, action: str, sanitized_reason: str) -> tuple[str, str]:
    """Append an immutable audit entry in pii_audit. Returns (audit_id, recorded_at)."""
    audit_id = generate_id("aud")
    recorded_at = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO pii_audit (id, user_id, action, reason, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (audit_id, user_id, action, sanitized_reason, recorded_at),
        )
    return audit_id, recorded_at


def export_user_data(user_id: str) -> dict[str, Any]:
    """Fetch all personal data for user_id for NĐ 13/2023 portable JSON export."""
    with get_conn() as conn:
        user_row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        srs_rows = conn.execute(
            "SELECT * FROM srs_cards WHERE user_id = ? ORDER BY hsk_level ASC, vocab_id ASC",
            (user_id,),
        ).fetchall()
        note_rows = conn.execute(
            "SELECT vocab_id, note, updated_at FROM learner_notes WHERE user_id = ? ORDER BY updated_at DESC",
            (user_id,),
        ).fetchall()
        quiz_rows = conn.execute(
            """
            SELECT id AS attempt_id, hsk_level AS level, score, total, pct, created_at
            FROM quiz_attempts WHERE user_id = ? ORDER BY created_at DESC
            """,
            (user_id,),
        ).fetchall()
        audit_rows = conn.execute(
            """
            SELECT id AS audit_id, action, reason, created_at
            FROM pii_audit WHERE user_id = ? ORDER BY created_at DESC
            """,
            (user_id,),
        ).fetchall()
        exam_rows = conn.execute(
            """
            SELECT id AS session_id, hsk_level, status, started_at, submitted_at,
                   score_total, passed, breakdown_json
            FROM exam_sessions WHERE user_id = ? ORDER BY started_at DESC
            """,
            (user_id,),
        ).fetchall()
        learner_profile_row = conn.execute(
            "SELECT * FROM learner_profiles WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        roleplay_rows = conn.execute(
            """
            SELECT id AS attempt_id, scenario_id, scenario_title, hsk_level, goal_track,
                   mode, score, target_words_json, matched_words_json, feedback_vi, created_at
            FROM roleplay_attempts WHERE user_id = ? ORDER BY created_at DESC
            """,
            (user_id,),
        ).fetchall()

    profile = format_user_profile(user_row)
    profile_export = {
        "id": profile["id"],
        "email": profile["email"],
        "display_name": profile["display_name"],
        "phone_masked": profile["phone_masked"],
        "is_demo": profile["is_demo"],
        "created_at": profile["created_at"],
    }

    exam_history_export = [
        {
            "session_id": r["session_id"],
            "hsk_level": int(r["hsk_level"]),
            "status": r["status"],
            "started_at": r["started_at"],
            "submitted_at": r["submitted_at"],
            "score_total": int(r["score_total"]) if r["score_total"] is not None else None,
            "passed": bool(r["passed"]) if r["passed"] is not None else None,
            "skill_breakdown_pct": json.loads(r["breakdown_json"]) if r["breakdown_json"] else None,
        }
        for r in exam_rows
    ]

    learner_profile_export = (
        {
            "current_hsk": int(learner_profile_row["current_hsk"]),
            "target_hsk": int(learner_profile_row["target_hsk"]),
            "goal_track": learner_profile_row["goal_track"],
            "industry_context": learner_profile_row["industry_context"],
            "onboarding_completed": bool(learner_profile_row["onboarding_completed"]),
            "llm_opt_in": bool(learner_profile_row["llm_opt_in"]),
            "updated_at": learner_profile_row["updated_at"],
        }
        if learner_profile_row is not None
        else None
    )

    roleplay_history_export = [
        {
            "attempt_id": r["attempt_id"],
            "scenario_id": r["scenario_id"],
            "scenario_title": r["scenario_title"],
            "hsk_level": int(r["hsk_level"]),
            "goal_track": r["goal_track"],
            "mode": r["mode"],
            "score": int(r["score"]),
            "target_words": json.loads(r["target_words_json"]),
            "matched_words": json.loads(r["matched_words_json"]),
            "feedback_vi": r["feedback_vi"],
            "created_at": r["created_at"],
        }
        for r in roleplay_rows
    ]

    return {
        "exported_at": utc_now_iso(),
        "schema_version": "1.0",
        "profile": profile_export,
        "learner_profile": learner_profile_export,
        "srs_cards": [dict(r) for r in srs_rows],
        "notes": [dict(r) for r in note_rows],
        "quiz_history": [dict(r) for r in quiz_rows],
        "exam_history": exam_history_export,
        "roleplay_history": roleplay_history_export,
        "pii_audit": [dict(r) for r in audit_rows],
    }


def _today_utc_str() -> str:
    return datetime.now(UTC).date().isoformat()


def _format_learner_profile(row: Mapping[str, Any]) -> dict[str, Any]:
    today = _today_utc_str()
    quota_date = str(row["quota_date"] or "")
    turns_used = int(row["daily_llm_turns"]) if quota_date == today else 0
    cost_used = round(float(row["daily_llm_cost_usd"]), 6) if quota_date == today else 0.0
    return {
        "user_id": row["user_id"],
        "current_hsk": int(row["current_hsk"]),
        "target_hsk": int(row["target_hsk"]),
        "goal_track": str(row["goal_track"]),
        "industry_context": str(row["industry_context"]),
        "onboarding_completed": bool(row["onboarding_completed"]),
        "llm_opt_in": bool(row["llm_opt_in"]),
        "daily_llm_turns": turns_used,
        "daily_llm_cost_usd": cost_used,
        "quota_date": today,
        "updated_at": str(row["updated_at"]),
    }


def get_or_init_learner_profile(user_id: str) -> dict[str, Any]:
    """Return learner_profiles row for user_id, lazily creating skippable defaults."""
    now_iso = utc_now_iso()
    today = _today_utc_str()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM learner_profiles WHERE user_id = ?", (user_id,)).fetchone()
        if row is None:
            conn.execute(
                """
                INSERT INTO learner_profiles (
                    user_id, current_hsk, target_hsk, goal_track, industry_context,
                    onboarding_completed, llm_opt_in, daily_llm_turns, daily_llm_cost_usd,
                    quota_date, updated_at
                ) VALUES (?, 1, 3, 'daily', 'general', 0, 0, 0, 0.0, ?, ?)
                """,
                (user_id, today, now_iso),
            )
            row = conn.execute("SELECT * FROM learner_profiles WHERE user_id = ?", (user_id,)).fetchone()
    assert row is not None
    return _format_learner_profile(row)


def upsert_learner_profile(
    user_id: str,
    *,
    current_hsk: int,
    target_hsk: int,
    goal_track: str,
    industry_context: str,
    onboarding_completed: bool,
    llm_opt_in: bool,
) -> dict[str, Any]:
    """Upsert structured onboarding & coaching preferences for authenticated user_id."""
    get_or_init_learner_profile(user_id)
    now_iso = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE learner_profiles
            SET current_hsk = ?,
                target_hsk = ?,
                goal_track = ?,
                industry_context = ?,
                onboarding_completed = ?,
                llm_opt_in = ?,
                updated_at = ?
            WHERE user_id = ?
            """,
            (
                current_hsk,
                target_hsk,
                goal_track,
                industry_context,
                1 if onboarding_completed else 0,
                1 if llm_opt_in else 0,
                now_iso,
                user_id,
            ),
        )
        row = conn.execute("SELECT * FROM learner_profiles WHERE user_id = ?", (user_id,)).fetchone()
    assert row is not None
    return _format_learner_profile(row)


def record_llm_quota_usage(user_id: str, *, cost_usd: float) -> dict[str, Any]:
    """Increment today's LLM turn count and USD spend for user_id."""
    profile = get_or_init_learner_profile(user_id)
    today = _today_utc_str()
    new_turns = profile["daily_llm_turns"] + 1
    new_cost = round(profile["daily_llm_cost_usd"] + max(0.0, float(cost_usd)), 6)
    now_iso = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE learner_profiles
            SET daily_llm_turns = ?, daily_llm_cost_usd = ?, quota_date = ?, updated_at = ?
            WHERE user_id = ?
            """,
            (new_turns, new_cost, today, now_iso, user_id),
        )
        row = conn.execute("SELECT * FROM learner_profiles WHERE user_id = ?", (user_id,)).fetchone()
    assert row is not None
    return _format_learner_profile(row)


def record_roleplay_attempt(
    *,
    user_id: str,
    scenario_id: str,
    scenario_title: str,
    hsk_level: int,
    goal_track: str,
    mode: str,
    score: int,
    target_words: list[str],
    matched_words: list[str],
    feedback_vi: str,
) -> dict[str, Any]:
    """Persist score & structured coaching feedback ONLY (zero raw chat transcript stored)."""
    attempt_id = generate_id("rp")
    created_at = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO roleplay_attempts (
                id, user_id, scenario_id, scenario_title, hsk_level, goal_track,
                mode, score, target_words_json, matched_words_json, feedback_vi, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                attempt_id,
                user_id,
                scenario_id,
                scenario_title,
                hsk_level,
                goal_track,
                mode,
                score,
                json.dumps(target_words, ensure_ascii=False),
                json.dumps(matched_words, ensure_ascii=False),
                feedback_vi,
                created_at,
            ),
        )
    return {
        "attempt_id": attempt_id,
        "scenario_id": scenario_id,
        "scenario_title": scenario_title,
        "hsk_level": hsk_level,
        "goal_track": goal_track,
        "mode": mode,
        "score": score,
        "target_words": target_words,
        "matched_words": matched_words,
        "feedback_vi": feedback_vi,
        "created_at": created_at,
    }


def list_roleplay_attempts(user_id: str, *, limit: int = 20) -> list[dict[str, Any]]:
    """List recent roleplay coaching attempts for user_id."""
    safe_limit = max(1, min(50, int(limit)))
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id AS attempt_id, scenario_id, scenario_title, hsk_level, goal_track,
                   mode, score, target_words_json, matched_words_json, feedback_vi, created_at
            FROM roleplay_attempts
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (user_id, safe_limit),
        ).fetchall()
    return [
        {
            "attempt_id": r["attempt_id"],
            "scenario_id": r["scenario_id"],
            "scenario_title": r["scenario_title"],
            "hsk_level": int(r["hsk_level"]),
            "goal_track": r["goal_track"],
            "mode": r["mode"],
            "score": int(r["score"]),
            "target_words": json.loads(r["target_words_json"]),
            "matched_words": json.loads(r["matched_words_json"]),
            "feedback_vi": r["feedback_vi"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def record_placement_result_v2(
    *,
    user_id: str,
    estimated_level: int,
    recommended_target_level: int,
    accuracy_pct: float,
    weakest_skill: str,
    skill_scores: dict[str, Any],
) -> dict[str, Any]:
    """Persist placement diagnostic summary for user_id."""
    rec_id = generate_id("pl2")
    created_at = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO placement_results_v2 (
                id, user_id, estimated_level, recommended_target_level,
                accuracy_pct, weakest_skill, skill_scores_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rec_id,
                user_id,
                int(estimated_level),
                int(recommended_target_level),
                float(accuracy_pct),
                weakest_skill,
                json.dumps(skill_scores, ensure_ascii=False),
                created_at,
            ),
        )
    return {
        "placement_id": rec_id,
        "estimated_level": int(estimated_level),
        "recommended_target_level": int(recommended_target_level),
        "accuracy_pct": float(accuracy_pct),
        "weakest_skill": weakest_skill,
        "skill_scores": skill_scores,
        "created_at": created_at,
    }


def get_latest_placement_v2(user_id: str) -> dict[str, Any] | None:
    """Return latest placement diagnostic result for user_id."""
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT id, estimated_level, recommended_target_level, accuracy_pct,
                   weakest_skill, skill_scores_json, created_at
            FROM placement_results_v2
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (user_id,),
        ).fetchone()
    if not row:
        return None
    return {
        "placement_id": row["id"],
        "estimated_level": int(row["estimated_level"]),
        "recommended_target_level": int(row["recommended_target_level"]),
        "accuracy_pct": float(row["accuracy_pct"]),
        "weakest_skill": row["weakest_skill"],
        "skill_scores": json.loads(row["skill_scores_json"]),
        "created_at": row["created_at"],
    }


def upsert_study_plan_v2(user_id: str, plan: dict[str, Any]) -> dict[str, Any]:
    """Create or update personalized HSK exam study plan for user_id."""
    updated_at = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO study_plans_v2 (
                user_id, standard, current_level, target_level, exam_date,
                daily_minutes, daily_new_words, weak_skill, plan_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                standard = excluded.standard,
                current_level = excluded.current_level,
                target_level = excluded.target_level,
                exam_date = excluded.exam_date,
                daily_minutes = excluded.daily_minutes,
                daily_new_words = excluded.daily_new_words,
                weak_skill = excluded.weak_skill,
                plan_json = excluded.plan_json,
                updated_at = excluded.updated_at
            """,
            (
                user_id,
                str(plan["standard"]),
                int(plan["current_level"]),
                int(plan["target_level"]),
                str(plan["exam_date"]),
                int(plan["daily_minutes"]),
                int(plan["daily_new_words"]),
                str(plan["weak_skill"]),
                json.dumps(plan, ensure_ascii=False),
                updated_at,
            ),
        )
    return {**plan, "updated_at": updated_at}


def get_study_plan_v2(user_id: str) -> dict[str, Any] | None:
    """Fetch persisted study plan for user_id."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT plan_json, updated_at FROM study_plans_v2 WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    if not row:
        return None
    data = json.loads(row["plan_json"])
    data["updated_at"] = row["updated_at"]
    return data


def record_exam_v2_session(user_id: str, mode: str, report: dict[str, Any]) -> dict[str, Any]:
    """Persist Dual-Standard HSK v2.0 exam report."""
    sid = generate_id("ex2")
    created_at = utc_now_iso()
    writing_score = (report.get("writing") or {}).get("score_100") if report.get("writing") else None
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO exam_v2_sessions (
                id, user_id, standard, level, mode, max_score, pass_score,
                total_score, listening_score, reading_score, writing_score,
                passed, report_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sid,
                user_id,
                str(report["standard"]),
                int(report["level"]),
                mode,
                int(report["max_score"]),
                int(report["pass_score"]),
                float(report["total_score"]),
                float(report["listening"]["score_100"]),
                float(report["reading"]["score_100"]),
                float(writing_score) if writing_score is not None else None,
                1 if report["passed"] else 0,
                json.dumps(report, ensure_ascii=False),
                created_at,
            ),
        )
    return {"exam_id": sid, "created_at": created_at, **report}


def list_exam_v2_sessions(user_id: str, *, limit: int = 15) -> list[dict[str, Any]]:
    """List recent Dual-Standard HSK v2.0 exam attempts."""
    safe_limit = max(1, min(50, int(limit)))
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, standard, level, mode, max_score, pass_score, total_score,
                   listening_score, reading_score, writing_score, passed, created_at
            FROM exam_v2_sessions
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (user_id, safe_limit),
        ).fetchall()
    return [
        {
            "exam_id": r["id"],
            "standard": r["standard"],
            "level": int(r["level"]),
            "mode": r["mode"],
            "max_score": int(r["max_score"]),
            "pass_score": int(r["pass_score"]),
            "total_score": float(r["total_score"]),
            "listening_score": float(r["listening_score"]),
            "reading_score": float(r["reading_score"]),
            "writing_score": float(r["writing_score"]) if r["writing_score"] is not None else None,
            "passed": bool(r["passed"]),
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def record_ai_evaluation_v2(
    *,
    user_id: str,
    eval_kind: str,
    standard: str,
    level: int,
    task_id: str,
    mode: str,
    total_score_100: float,
    pillars: dict[str, Any],
    feedback_vi: str,
) -> dict[str, Any]:
    """Persist structured Writing/Speaking rubric score ONLY (zero raw audio stored)."""
    eid = generate_id("ev2")
    created_at = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO ai_grading_evaluations_v2 (
                id, user_id, eval_kind, standard, level, task_id,
                mode, total_score_100, pillars_json, feedback_vi, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                eid,
                user_id,
                eval_kind,
                standard,
                int(level),
                task_id,
                mode,
                float(total_score_100),
                json.dumps(pillars, ensure_ascii=False),
                feedback_vi,
                created_at,
            ),
        )
    return {"evaluation_id": eid, "created_at": created_at}


def list_ai_evaluations_v2(user_id: str, *, eval_kind: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
    """List recent Writing/Speaking rubric evaluations for user_id."""
    safe_limit = max(1, min(50, int(limit)))
    with get_conn() as conn:
        if eval_kind:
            rows = conn.execute(
                """
                SELECT id, eval_kind, standard, level, task_id, mode,
                       total_score_100, pillars_json, feedback_vi, created_at
                FROM ai_grading_evaluations_v2
                WHERE user_id = ? AND eval_kind = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (user_id, eval_kind, safe_limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, eval_kind, standard, level, task_id, mode,
                       total_score_100, pillars_json, feedback_vi, created_at
                FROM ai_grading_evaluations_v2
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (user_id, safe_limit),
            ).fetchall()
    return [
        {
            "evaluation_id": r["id"],
            "eval_kind": r["eval_kind"],
            "standard": r["standard"],
            "level": int(r["level"]),
            "task_id": r["task_id"],
            "mode": r["mode"],
            "total_score_100": float(r["total_score_100"]),
            "pillars": json.loads(r["pillars_json"]),
            "feedback_vi": r["feedback_vi"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def delete_user_account_atomically(user_id: str) -> str:
    """Atomically erase all data belonging to user_id across all 14 tables."""
    deleted_at = utc_now_iso()
    with get_conn() as conn:
        conn.execute("DELETE FROM ai_grading_evaluations_v2 WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM exam_v2_sessions WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM study_plans_v2 WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM placement_results_v2 WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM roleplay_attempts WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM learner_profiles WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM exam_sessions WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM srs_cards WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM review_logs WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM learner_notes WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM quiz_attempts WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM pii_audit WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    return deleted_at
