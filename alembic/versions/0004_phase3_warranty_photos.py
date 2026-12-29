"""Phase 3 schema: customer_products, sales_records, notifications.

Revision ID: 0004_phase3_warranty_photos
Revises: 0003_phase2_manuals_packets
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_phase3_warranty_photos"
down_revision: Union[str, None] = "0003_phase2_manuals_packets"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "customer_products",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("company_id", sa.String(length=64), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("customer_id", sa.String(length=64), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("product_id", sa.String(length=64), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("serial", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("purchase_date", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_customer_products_company_id", "customer_products", ["company_id"])

    op.create_table(
        "sales_records",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("company_id", sa.String(length=64), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("serial", sa.String(length=128), nullable=False),
        sa.Column("model", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("sale_date", sa.String(length=32), nullable=False),
        sa.Column("dealer", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.UniqueConstraint("company_id", "serial", name="uq_sales_company_serial"),
    )
    op.create_index("ix_sales_records_company_id", "sales_records", ["company_id"])
    op.create_index("ix_sales_records_serial", "sales_records", ["serial"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.String(length=64), primary_key=True),
        sa.Column("company_id", sa.String(length=64), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("ticket_id", sa.Integer(), sa.ForeignKey("tickets.id"), nullable=True),
        sa.Column("kind", sa.String(length=64), nullable=False, server_default="ticket_created"),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column("read", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_notifications_company_id", "notifications", ["company_id"])


def downgrade() -> None:
    op.drop_table("notifications")
    op.drop_table("sales_records")
    op.drop_table("customer_products")
