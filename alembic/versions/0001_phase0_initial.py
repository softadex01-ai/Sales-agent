"""Phase 0 initial schema: companies, messages, facts, tickets, usage_logs.

Revision ID: 0001_phase0_initial
Revises:
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_phase0_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("slug", sa.String(length=64), nullable=False, unique=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("persona", sa.Text(), nullable=False, server_default=""),
        sa.Column("escalation_keywords", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("api_key_hash", sa.String(length=128), nullable=False),
        sa.Column("channel_secrets_encrypted", sa.Text(), nullable=False, server_default=""),
        sa.Column("wa_phone_number_id", sa.String(length=64), nullable=True),
        sa.Column("plan", sa.String(length=64), nullable=False, server_default="demo"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("daily_token_budget", sa.Integer(), nullable=False, server_default="50000"),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_companies_slug", "companies", ["slug"], unique=True)
    op.create_index("ix_companies_wa_phone_number_id", "companies", ["wa_phone_number_id"])

    op.create_table(
        "messages",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tenant", sa.String(length=64), nullable=False),
        sa.Column("customer", sa.String(length=64), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("ts", sa.Float(), nullable=False),
    )
    op.create_index("idx_msg", "messages", ["tenant", "customer", "id"])
    op.create_index("ix_messages_tenant", "messages", ["tenant"])
    op.create_index("ix_messages_customer", "messages", ["customer"])

    op.create_table(
        "facts",
        sa.Column("tenant", sa.String(length=64), primary_key=True),
        sa.Column("customer", sa.String(length=64), primary_key=True),
        sa.Column("facts", sa.Text(), nullable=False, server_default="[]"),
    )

    op.create_table(
        "tickets",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tenant", sa.String(length=64), nullable=False),
        sa.Column("customer", sa.String(length=64), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("sentiment", sa.String(length=32), nullable=False, server_default="neutral"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="open"),
        sa.Column("ts", sa.Float(), nullable=False),
    )
    op.create_index("ix_tickets_tenant", "tickets", ["tenant"])
    op.create_index("ix_tickets_customer", "tickets", ["customer"])

    op.create_table(
        "usage_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tenant", sa.String(length=64), nullable=False),
        sa.Column("customer", sa.String(length=64), nullable=True),
        sa.Column("model", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ts", sa.Float(), nullable=False),
    )
    op.create_index("idx_usage_tenant_ts", "usage_logs", ["tenant", "ts"])
    op.create_index("ix_usage_logs_tenant", "usage_logs", ["tenant"])


def downgrade() -> None:
    op.drop_table("usage_logs")
    op.drop_table("tickets")
    op.drop_table("facts")
    op.drop_table("messages")
    op.drop_table("companies")
