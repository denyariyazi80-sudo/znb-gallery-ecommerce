"""Record Biteship webhook deliveries and actual shipping cost.

Revision ID: 0008_biteship_webhook_events
Revises: 0007_loyalty_rewards
"""
from alembic import op
import sqlalchemy as sa

revision = "0008_biteship_webhook_events"
down_revision = "0007_loyalty_rewards"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("actual_shipping_cost", sa.Integer(), nullable=True))
    op.create_table(
        "biteship_webhook_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("delivery_id", sa.String(length=100), nullable=False),
        sa.Column("event", sa.String(length=40), nullable=False),
        sa.Column("biteship_order_id", sa.String(length=80), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_biteship_webhook_events_delivery_id", "biteship_webhook_events", ["delivery_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_biteship_webhook_events_delivery_id", table_name="biteship_webhook_events")
    op.drop_table("biteship_webhook_events")
    op.drop_column("orders", "actual_shipping_cost")
