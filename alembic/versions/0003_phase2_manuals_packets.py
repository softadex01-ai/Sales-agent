"""Phase 2 schema: manuals and packets tables.

Revision ID: 0003_phase2_manuals_packets
Revises: 0002_phase1_accounts_roles
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_phase2_manuals_packets"
down_revision: Union[str, None] = "0002_phase1_accounts_roles"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "manuals",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("company_id", sa.String(length=64), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("product_id", sa.String(length=64), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("filename_original", sa.String(length=255), nullable=False),
        sa.Column("stored_path", sa.String(length=500), nullable=False),
        sa.Column("content_hash", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="queued"),
        sa.Column("pages", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("windows_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("windows_done", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("packets_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_manuals_company_id", "manuals", ["company_id"])
    op.create_index("ix_manuals_product_id", "manuals", ["product_id"])

    op.create_table(
        "packets",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("company_id", sa.String(length=64), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("product_id", sa.String(length=64), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("manual_id", sa.String(length=64), sa.ForeignKey("manuals.id"), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("symptom", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("text_hash", sa.String(length=64), nullable=False),
        sa.Column("page_from", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("page_to", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("edited_by_human", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.UniqueConstraint("manual_id", "text_hash", name="uq_packet_manual_hash"),
    )
    op.create_index("ix_packets_company_id", "packets", ["company_id"])
    op.create_index("ix_packets_product_id", "packets", ["product_id"])
    op.create_index("ix_packets_manual_id", "packets", ["manual_id"])
    op.create_index("ix_packets_category", "packets", ["category"])
    op.create_index("ix_packets_text_hash", "packets", ["text_hash"])


def downgrade() -> None:
    op.drop_table("packets")
    op.drop_table("manuals")
