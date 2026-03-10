"""initial memledger schema

Revision ID: 20260310_0001
Revises:
Create Date: 2026-03-10 21:40:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260310_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "memory_events",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("event_type", sa.String(length=120), nullable=False),
        sa.Column("source", sa.String(length=120), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "memories",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("importance", sa.Float(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("source_event_id", sa.String(length=64), sa.ForeignKey("memory_events.id"), nullable=False),
    )
    op.create_table(
        "memory_edges",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("source_memory_id", sa.String(length=64), sa.ForeignKey("memories.id"), nullable=False),
        sa.Column("target_memory_id", sa.String(length=64), sa.ForeignKey("memories.id"), nullable=False),
        sa.Column("edge_type", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "recall_runs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "recall_run_items",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("recall_run_id", sa.String(length=64), sa.ForeignKey("recall_runs.id"), nullable=False),
        sa.Column("memory_id", sa.String(length=64), sa.ForeignKey("memories.id"), nullable=False),
        sa.Column("selected", sa.Boolean(), nullable=False),
        sa.Column("reason", sa.String(length=120), nullable=True),
        sa.Column("total_score", sa.Float(), nullable=True),
        sa.Column("breakdown", sa.JSON(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=True),
    )
    op.create_table(
        "retention_policies",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False, unique=True),
        sa.Column("memory_kind", sa.String(length=40), nullable=True),
        sa.Column("max_age_days", sa.Integer(), nullable=False),
        sa.Column("target_status", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("retention_policies")
    op.drop_table("recall_run_items")
    op.drop_table("recall_runs")
    op.drop_table("memory_edges")
    op.drop_table("memories")
    op.drop_table("memory_events")
