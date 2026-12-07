"""Add Midtrans Snap session fields to orders.

Revision ID: 0005_midtrans_snap
Revises: 0004_order_customer_link
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_midtrans_snap"
down_revision = "0004_order_customer_link"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("payment_token", sa.String(length=500), nullable=True))
    op.add_column("orders", sa.Column("payment_url", sa.String(length=1000), nullable=True))
    op.add_column("orders", sa.Column("payment_session_created_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "payment_session_created_at")
    op.drop_column("orders", "payment_url")
    op.drop_column("orders", "payment_token")
