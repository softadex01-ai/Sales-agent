"""Phase 1 schema: plans, users, invitations, refresh_tokens, password_reset_tokens,
products, customers, conversations, ticket_events, audit_logs + column extensions.

Revision ID: 0002_phase1_accounts_roles
Revises: 0001_phase0_initial
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_phase1_accounts_roles"
down_revision: Union[str, None] = "0001_phase0_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "plans",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("name", sa.String(length=64), nullable=False, unique=True),
        sa.Column("max_messages_per_month", sa.Integer(), nullable=False, server_default="1000"),
        sa.Column("max_manuals", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("max_team_seats", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("created_at", sa.Float(), nullable=False),
    )

    with op.batch_alter_table("companies") as batch:
        batch.add_column(sa.Column("plan_id", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("ticket_prefix", sa.String(length=10), nullable=False, server_default="TKT"))
        batch.add_column(sa.Column("ticket_counter", sa.Integer(), nullable=False, server_default="0"))

    op.create_table(
        "users",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("company_id", sa.String(length=64), sa.ForeignKey("companies.id"), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="team_member"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("failed_logins", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.Float(), nullable=True),
        sa.Column("last_login_at", sa.Float(), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_users_company_id", "users", ["company_id"])
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "invitations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("company_id", sa.String(length=64), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="team_member"),
        sa.Column("token_hash", sa.String(length=128), nullable=False, unique=True),
        sa.Column("expires_at", sa.Float(), nullable=False),
        sa.Column("used_at", sa.Float(), nullable=True),
        sa.Column("created_by", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_invitations_company_id", "invitations", ["company_id"])

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("user_id", sa.String(length=64), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("family_id", sa.String(length=64), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False, unique=True),
        sa.Column("expires_at", sa.Float(), nullable=False),
        sa.Column("revoked_at", sa.Float(), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("user_id", sa.String(length=64), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False, unique=True),
        sa.Column("expires_at", sa.Float(), nullable=False),
        sa.Column("used_at", sa.Float(), nullable=True),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])

    op.create_table(
        "products",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("company_id", sa.String(length=64), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("model", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("category", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("warranty_months", sa.Integer(), nullable=False, server_default="12"),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_products_company_id", "products", ["company_id"])

    op.create_table(
        "customers",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("company_id", sa.String(length=64), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("external_id", sa.String(length=128), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("phone", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("email", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("address", sa.Text(), nullable=False, server_default=""),
        sa.Column("city", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.UniqueConstraint("company_id", "channel", "external_id", name="uq_customer_company_channel_ext"),
    )
    op.create_index("ix_customers_company_id", "customers", ["company_id"])

    op.create_table(
        "conversations",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("company_id", sa.String(length=64), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("customer_id", sa.String(length=64), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False, server_default="agent"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="open"),
        sa.Column("escalated", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("sentiment", sa.String(length=32), nullable=False, server_default="neutral"),
        sa.Column("handoff_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("state_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("last_message_at", sa.Float(), nullable=False),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_conversations_company_id", "conversations", ["company_id"])
    op.create_index("ix_conversations_customer_id", "conversations", ["customer_id"])

    with op.batch_alter_table("messages") as batch:
        batch.add_column(sa.Column("packet_ids_json", sa.Text(), nullable=False, server_default="[]"))
        batch.add_column(sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"))

    with op.batch_alter_table("tickets") as batch:
        batch.add_column(sa.Column("ticket_number", sa.String(length=32), nullable=True))
        batch.add_column(sa.Column("ticket_type", sa.String(length=32), nullable=False, server_default="escalation"))
        batch.add_column(sa.Column("product_id", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("serial", sa.String(length=128), nullable=False, server_default=""))
        batch.add_column(sa.Column("purchase_date", sa.String(length=32), nullable=False, server_default=""))
        batch.add_column(sa.Column("warranty_status", sa.String(length=32), nullable=False, server_default="unknown"))
        batch.add_column(sa.Column("warranty_source", sa.String(length=32), nullable=False, server_default="none"))
        batch.add_column(sa.Column("problem", sa.Text(), nullable=False, server_default=""))
        batch.add_column(sa.Column("steps_tried_json", sa.Text(), nullable=False, server_default="[]"))
        batch.add_column(sa.Column("name", sa.String(length=200), nullable=False, server_default=""))
        batch.add_column(sa.Column("phone", sa.String(length=64), nullable=False, server_default=""))
        batch.add_column(sa.Column("email", sa.String(length=255), nullable=False, server_default=""))
        batch.add_column(sa.Column("address", sa.Text(), nullable=False, server_default=""))
        batch.add_column(sa.Column("city", sa.String(length=100), nullable=False, server_default=""))
        batch.add_column(sa.Column("assigned_to", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("needs_human_verification", sa.Boolean(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("updated_at", sa.Float(), nullable=False, server_default="0"))

    op.create_table(
        "ticket_events",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("ticket_id", sa.Integer(), sa.ForeignKey("tickets.id"), nullable=False),
        sa.Column("company_id", sa.String(length=64), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("actor", sa.String(length=64), nullable=False, server_default="system"),
        sa.Column("event", sa.String(length=64), nullable=False),
        sa.Column("from_status", sa.String(length=32), nullable=True),
        sa.Column("to_status", sa.String(length=32), nullable=True),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_ticket_events_ticket_id", "ticket_events", ["ticket_id"])
    op.create_index("ix_ticket_events_company_id", "ticket_events", ["company_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("company_id", sa.String(length=64), nullable=True),
        sa.Column("user_id", sa.String(length=64), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("target_type", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("target_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("ip", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("meta", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_audit_logs_company_id", "audit_logs", ["company_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("ticket_events")
    with op.batch_alter_table("tickets") as batch:
        for col in (
            "ticket_number", "ticket_type", "product_id", "serial", "purchase_date",
            "warranty_status", "warranty_source", "problem", "steps_tried_json",
            "name", "phone", "email", "address", "city", "assigned_to",
            "needs_human_verification", "updated_at",
        ):
            batch.drop_column(col)
    with op.batch_alter_table("messages") as batch:
        for col in ("packet_ids_json", "prompt_tokens", "completion_tokens"):
            batch.drop_column(col)
    op.drop_table("conversations")
    op.drop_table("customers")
    op.drop_table("products")
    op.drop_table("password_reset_tokens")
    op.drop_table("refresh_tokens")
    op.drop_table("invitations")
    op.drop_table("users")
    with op.batch_alter_table("companies") as batch:
        batch.drop_column("plan_id")
        batch.drop_column("ticket_prefix")
        batch.drop_column("ticket_counter")
    op.drop_table("plans")
