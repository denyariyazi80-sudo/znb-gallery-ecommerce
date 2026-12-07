"""Add Biteship quote and shipment metadata.

Revision ID: 0006_biteship_shipping
Revises: 0005_midtrans_snap
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_biteship_shipping"
down_revision = "0005_midtrans_snap"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("shipping_service", sa.String(length=120), nullable=True))
    op.add_column("orders", sa.Column("shipping_status", sa.String(length=40), nullable=True))
    op.add_column("orders", sa.Column("shipping_quote_id", sa.String(length=64), nullable=True))
    op.add_column("orders", sa.Column("destination_postal_code", sa.String(length=10), nullable=True))
    op.add_column("orders", sa.Column("biteship_order_id", sa.String(length=80), nullable=True))
    op.create_table(
        "shipping_quotes",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("destination_postal_code", sa.String(length=10), nullable=False),
        sa.Column("courier_company", sa.String(length=60), nullable=False),
        sa.Column("courier_name", sa.String(length=80), nullable=False),
        sa.Column("courier_type", sa.String(length=40), nullable=False),
        sa.Column("service_name", sa.String(length=120), nullable=False),
        sa.Column("service_code", sa.String(length=40), nullable=False),
        sa.Column("price", sa.Integer(), nullable=False),
        sa.Column("duration", sa.String(length=60), nullable=True),
        sa.Column("available_for_cash_on_delivery", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_by_order_number", sa.String(length=40), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("shipping_quotes")
    op.drop_column("orders", "biteship_order_id")
    op.drop_column("orders", "destination_postal_code")
    op.drop_column("orders", "shipping_quote_id")
    op.drop_column("orders", "shipping_status")
    op.drop_column("orders", "shipping_service")
