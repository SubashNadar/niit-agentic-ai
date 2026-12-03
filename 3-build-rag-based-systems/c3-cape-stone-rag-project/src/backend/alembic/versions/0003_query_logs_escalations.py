"""query_logs + escalations tables

STRATEGY.md §4 Stage 4 (routing decision logging for future eval) and §7 (human-handoff
escalation queue).

Revision ID: 0003_query_logs_escalations
Revises: 0002_pgvector_chunks
Create Date: 2026-08-28

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ENUM as PGEnum
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision: str = "0003_query_logs_escalations"
down_revision: str | None = "0002_pgvector_chunks"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # create_type=False: see the matching comment in 0002_pgvector_chunks.py — the type
    # is created explicitly, once, below; op.create_table() must not also attempt it.
    # Must use the postgresql-dialect ENUM (not generic sa.Enum) for create_type to
    # actually take effect on the instance used by the table-creation DDL visitor.
    route_type = PGEnum(
        "RAG", "SQL", "HYBRID", "CLARIFY", name="route_type", create_type=False
    )
    escalation_status = PGEnum(
        "pending", "in_review", "resolved", name="escalation_status", create_type=False
    )
    route_type.create(op.get_bind(), checkfirst=True)
    escalation_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "query_logs",
        sa.Column("query_log_id", UUID(as_uuid=True), primary_key=True),
        sa.Column("query_text", sa.Text(), nullable=False),
        sa.Column("route", route_type),
        sa.Column("confidence", sa.Float()),
        sa.Column("entities", JSONB(), server_default="{}"),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )

    op.create_table(
        "escalations",
        sa.Column("escalation_id", UUID(as_uuid=True), primary_key=True),
        sa.Column("status", escalation_status, server_default="pending"),
        sa.Column("conversation", JSONB(), server_default="[]"),
        sa.Column("final_answer_attempt", sa.Text()),
        sa.Column("retrieved_sources", JSONB(), server_default="[]"),
        sa.Column("failed_guardrails", JSONB(), server_default="[]"),
        sa.Column("routing_trace", JSONB(), server_default="{}"),
        sa.Column("suggested_reviewer_expertise", JSONB(), server_default="[]"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("resolved_at", sa.DateTime()),
    )


def downgrade() -> None:
    op.drop_table("escalations")
    op.drop_table("query_logs")
    sa.Enum(name="escalation_status").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="route_type").drop(op.get_bind(), checkfirst=True)
