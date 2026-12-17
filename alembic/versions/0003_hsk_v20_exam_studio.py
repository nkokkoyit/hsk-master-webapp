"""Add HSK v2.0 Exam Studio tables (placement_results_v2, study_plans_v2, exam_v2_sessions, ai_grading_evaluations_v2).

Revision ID: 0003_hsk_v20_exam_studio
Revises: 0002_hsk_v15_profile_roleplay
Create Date: 2026-12-17 06:45:00+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_hsk_v20_exam_studio"
down_revision: str | Sequence[str] | None = "0002_hsk_v15_profile_roleplay"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create normalized v2.0 placement, study plan, dual-standard exam & AI grading tables (zero raw audio)."""
    op.create_table(
        "placement_results_v2",
        sa.Column("id", sa.Text(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Text(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("estimated_level", sa.Integer(), nullable=False),
        sa.Column("recommended_target_level", sa.Integer(), nullable=False),
        sa.Column("accuracy_pct", sa.Double(), nullable=False),
        sa.Column("weakest_skill", sa.Text(), nullable=False),
        sa.Column("skill_scores_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
    )
    op.create_index("idx_placement_v2_user", "placement_results_v2", ["user_id", "created_at"])

    op.create_table(
        "study_plans_v2",
        sa.Column("user_id", sa.Text(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, nullable=False),
        sa.Column("standard", sa.Text(), nullable=False, server_default="hsk30"),
        sa.Column("current_level", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("target_level", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("exam_date", sa.Text(), nullable=False),
        sa.Column("daily_minutes", sa.Integer(), nullable=False, server_default="45"),
        sa.Column("daily_new_words", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("weak_skill", sa.Text(), nullable=False, server_default="listening"),
        sa.Column("plan_json", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
    )

    op.create_table(
        "exam_v2_sessions",
        sa.Column("id", sa.Text(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Text(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("standard", sa.Text(), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column("max_score", sa.Integer(), nullable=False),
        sa.Column("pass_score", sa.Integer(), nullable=False),
        sa.Column("total_score", sa.Double(), nullable=False),
        sa.Column("listening_score", sa.Double(), nullable=False),
        sa.Column("reading_score", sa.Double(), nullable=False),
        sa.Column("writing_score", sa.Double(), nullable=True),
        sa.Column("passed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("report_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
    )
    op.create_index("idx_exam_v2_user", "exam_v2_sessions", ["user_id", "created_at"])

    op.create_table(
        "ai_grading_evaluations_v2",
        sa.Column("id", sa.Text(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Text(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("eval_kind", sa.Text(), nullable=False),  # writing | speaking
        sa.Column("standard", sa.Text(), nullable=False, server_default="hsk30"),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.Text(), nullable=False, server_default="custom"),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column("total_score_100", sa.Double(), nullable=False),
        sa.Column("pillars_json", sa.Text(), nullable=False),
        sa.Column("feedback_vi", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
    )
    op.create_index("idx_ai_eval_v2_user", "ai_grading_evaluations_v2", ["user_id", "eval_kind", "created_at"])


def downgrade() -> None:
    """Drop all v2.0 tables cleanly."""
    op.drop_index("idx_ai_eval_v2_user", table_name="ai_grading_evaluations_v2")
    op.drop_table("ai_grading_evaluations_v2")
    op.drop_index("idx_exam_v2_user", table_name="exam_v2_sessions")
    op.drop_table("exam_v2_sessions")
    op.drop_table("study_plans_v2")
    op.drop_index("idx_placement_v2_user", table_name="placement_results_v2")
    op.drop_table("placement_results_v2")
