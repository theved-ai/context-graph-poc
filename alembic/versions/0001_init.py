"""init schema

Revision ID: 0001_init
Revises:
Create Date: 2026-05-29
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_init"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "decision_trace",
        sa.Column("issue_id", sa.BigInteger(), primary_key=True),
        sa.Column("schema_version", sa.String(120), nullable=False),
        sa.Column("trajectory_type_code", sa.String(8), nullable=False),
        sa.Column("input_state", postgresql.JSONB(), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("opened_by_login", sa.String(120), nullable=False),
        sa.Column("opened_by_role", sa.String(20), nullable=False),
    )
    op.create_index("ix_decision_trace_trajectory_type_code", "decision_trace", ["trajectory_type_code"])

    op.create_table(
        "event",
        sa.Column("trace_id", sa.BigInteger(), sa.ForeignKey("decision_trace.issue_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("event_index", sa.Integer(), primary_key=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_login", sa.String(120), nullable=False),
        sa.Column("actor_role", sa.String(20), nullable=False),
        sa.Column("action_type", sa.String(30), nullable=False),
        sa.Column("target_kind", sa.String(20), nullable=True),
        sa.Column("target_value", sa.String(255), nullable=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
    )
    op.create_index("ix_event_payload_gin", "event", ["payload"], postgresql_using="gin")
    op.create_index("ix_event_action_type", "event", ["action_type"])

    op.create_table(
        "linked_pr",
        sa.Column("trace_id", sa.BigInteger(), sa.ForeignKey("decision_trace.issue_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("pr_id", sa.BigInteger(), primary_key=True),
        sa.Column("opened_by_login", sa.String(120), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("files_touched", postgresql.ARRAY(sa.Text()), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("merged", sa.Boolean(), nullable=False),
        sa.Column("merged_by_login", sa.String(120), nullable=True),
        sa.Column("merged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closes_via_link_phrase", sa.String(40), nullable=True),
        sa.Column("review_history", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
    )

    op.create_table(
        "outcome",
        sa.Column("trace_id", sa.BigInteger(), sa.ForeignKey("decision_trace.issue_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("closure_type", sa.String(30), nullable=False),
        sa.Column("state_reason", sa.String(40), nullable=True),
        sa.Column("closed_by_login", sa.String(120), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("time_to_close_seconds", sa.Integer(), nullable=False),
        sa.Column("reopen_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_outcome_closure_type", "outcome", ["closure_type"])

    op.create_table(
        "mention_event_record",
        sa.Column("trace_id", sa.BigInteger(), sa.ForeignKey("decision_trace.issue_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("event_index", sa.Integer(), primary_key=True),
        sa.Column("placement", sa.String(20), nullable=False),
        sa.Column("mentioner_login", sa.String(120), nullable=True),
        sa.Column("mentioned_login", sa.String(120), nullable=False),
        sa.Column("mentioned_role", sa.String(20), nullable=False),
        sa.Column("decisive_signal", sa.Numeric(5, 4), nullable=False, server_default="0"),
        sa.Column("state_at_mention", postgresql.JSONB(), nullable=False),
        sa.Column("post_mention_action_indices", postgresql.ARRAY(sa.Integer()), nullable=False, server_default=sa.text("'{}'")),
    )
    op.create_index("ix_mention_event_placement", "mention_event_record", ["placement"])
    op.create_index("ix_mention_event_mentioned_login", "mention_event_record", ["mentioned_login"])


def downgrade() -> None:
    op.drop_table("mention_event_record")
    op.drop_table("outcome")
    op.drop_table("linked_pr")
    op.drop_table("event")
    op.drop_table("decision_trace")
