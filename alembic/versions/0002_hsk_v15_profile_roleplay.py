"""Add learner_profiles and roleplay_attempts tables for HSK v1.5.

Revision ID: 0002_hsk_v15_profile_roleplay
Revises: 0001_initial_hsk_schema
Create Date: 2026-12-14 02:40:00+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_hsk_v15_profile_roleplay"
down_revision: str | Sequence[str] | None = "0001_initial_hsk_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create learner_profiles and roleplay_attempts tables (no raw transcripts)."""
    op.create_table(
        "learner_profiles",
        sa.Column(
            "user_id",
            sa.Text(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
            nullable=False,
        ),
        sa.Column("current_hsk", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("target_hsk", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("goal_track", sa.Text(), nullable=False, server_default="daily"),
        sa.Column("industry_context", sa.Text(), nullable=False, server_default="general"),
        sa.Column("onboarding_completed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("llm_opt_in", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("daily_llm_turns", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("daily_llm_cost_usd", sa.Double(), nullable=False, server_default="0.0"),
        sa.Column("quota_date", sa.Text(), nullable=False, server_default=""),
        sa.Column("updated_at", sa.Text(), nullable=False),
    )

    op.create_table(
        "roleplay_attempts",
        sa.Column("id", sa.Text(), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            sa.Text(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("scenario_id", sa.Text(), nullable=False),
        sa.Column("scenario_title", sa.Text(), nullable=False),
        sa.Column("hsk_level", sa.Integer(), nullable=False),
        sa.Column("goal_track", sa.Text(), nullable=False),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("target_words_json", sa.Text(), nullable=False),
        sa.Column("matched_words_json", sa.Text(), nullable=False),
        sa.Column("feedback_vi", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
    )
    op.create_index("idx_roleplay_user_date", "roleplay_attempts", ["user_id", "created_at"])


def downgrade() -> None:
    """Drop roleplay_attempts and learner_profiles cleanly."""
    op.drop_index("idx_roleplay_user_date", table_name="roleplay_attempts")
    op.drop_table("roleplay_attempts")
    op.drop_table("learner_profiles")
