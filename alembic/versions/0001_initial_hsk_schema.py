"""Initial HSK Master WebApp 8-table schema (Dual-Backend SQLite + PostgreSQL 16).

Revision ID: 0001_initial_hsk_schema
Revises:
Create Date: 2026-12-06 15:18:00+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_initial_hsk_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create all 8 HSK Master tables and 7 performance/scoping indexes."""
    op.create_table(
        "users",
        sa.Column("id", sa.Text(), primary_key=True, nullable=False),
        sa.Column("email", sa.Text(), nullable=False, unique=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("password_salt", sa.Text(), nullable=False),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("is_demo", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.Text(), nullable=False),
    )

    op.create_table(
        "sessions",
        sa.Column("token_hash", sa.Text(), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Text(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.Text(), nullable=False),
    )
    op.create_index("idx_sessions_user", "sessions", ["user_id"])

    op.create_table(
        "srs_cards",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Text(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("vocab_id", sa.Text(), nullable=False),
        sa.Column("hsk_level", sa.Integer(), nullable=False),
        sa.Column("repetitions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("interval_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ease_factor", sa.Double(), nullable=False, server_default="2.5"),
        sa.Column("last_quality", sa.Integer(), nullable=True),
        sa.Column("due_at", sa.Text(), nullable=False),
        sa.Column("last_reviewed_at", sa.Text(), nullable=True),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.UniqueConstraint("user_id", "vocab_id", name="uq_srs_cards_user_vocab"),
    )
    op.create_index("idx_srs_user_level_due", "srs_cards", ["user_id", "hsk_level", "due_at"])

    op.create_table(
        "review_logs",
        sa.Column("id", sa.Text(), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Text(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("vocab_id", sa.Text(), nullable=False),
        sa.Column("hsk_level", sa.Integer(), nullable=False),
        sa.Column("quality", sa.Integer(), nullable=False),
        sa.Column("reviewed_at", sa.Text(), nullable=False),
    )
    op.create_index("idx_review_logs_user_date", "review_logs", ["user_id", "reviewed_at"])

    op.create_table(
        "learner_notes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Text(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("vocab_id", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
        sa.UniqueConstraint("user_id", "vocab_id", name="uq_learner_notes_user_vocab"),
    )
    op.create_index("idx_notes_user", "learner_notes", ["user_id"])

    op.create_table(
        "quiz_attempts",
        sa.Column("id", sa.Text(), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Text(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("hsk_level", sa.Integer(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("pct", sa.Double(), nullable=False),
        sa.Column("details_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
    )
    op.create_index("idx_quiz_user_date", "quiz_attempts", ["user_id", "created_at"])

    op.create_table(
        "pii_audit",
        sa.Column("id", sa.Text(), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Text(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
    )
    op.create_index("idx_pii_audit_user", "pii_audit", ["user_id", "created_at"])

    op.create_table(
        "exam_sessions",
        sa.Column("id", sa.Text(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Text(), nullable=False),
        sa.Column("hsk_level", sa.Integer(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="IN_PROGRESS"),
        sa.Column("started_at", sa.Text(), nullable=False),
        sa.Column("deadline_at", sa.Text(), nullable=False),
        sa.Column("submitted_at", sa.Text(), nullable=True),
        sa.Column("last_checkpoint_seq", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("questions_json", sa.Text(), nullable=False),
        sa.Column("answers_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("score_total", sa.Integer(), nullable=True),
        sa.Column("passed", sa.Integer(), nullable=True),
        sa.Column("breakdown_json", sa.Text(), nullable=True),
    )
    op.create_index("idx_exam_user_status", "exam_sessions", ["user_id", "status", "started_at"])


def downgrade() -> None:
    """Drop all 7 indexes and 8 tables cleanly in reverse FK dependency order."""
    op.drop_index("idx_exam_user_status", table_name="exam_sessions")
    op.drop_table("exam_sessions")

    op.drop_index("idx_pii_audit_user", table_name="pii_audit")
    op.drop_table("pii_audit")

    op.drop_index("idx_quiz_user_date", table_name="quiz_attempts")
    op.drop_table("quiz_attempts")

    op.drop_index("idx_notes_user", table_name="learner_notes")
    op.drop_table("learner_notes")

    op.drop_index("idx_review_logs_user_date", table_name="review_logs")
    op.drop_table("review_logs")

    op.drop_index("idx_srs_user_level_due", table_name="srs_cards")
    op.drop_table("srs_cards")

    op.drop_index("idx_sessions_user", table_name="sessions")
    op.drop_table("sessions")

    op.drop_table("users")
