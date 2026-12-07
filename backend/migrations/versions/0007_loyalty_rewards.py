"""Add configurable loyalty rewards and coupon redemption.

Revision ID: 0007_loyalty_rewards
Revises: 0006_biteship_shipping
"""
from alembic import op
import sqlalchemy as sa

revision = "0007_loyalty_rewards"
down_revision = "0006_biteship_shipping"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("discount_amount", sa.Integer(), server_default="0", nullable=False))
    op.add_column("orders", sa.Column("reward_code", sa.String(length=40), nullable=True))

    op.create_table(
        "rewards",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("points_cost", sa.Integer(), nullable=False),
        sa.Column("discount_value", sa.Integer(), nullable=False),
        sa.Column("stock", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_rewards_id", "rewards", ["id"], unique=False)

    op.create_table(
        "reward_redemptions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("reward_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("points_spent", sa.Integer(), nullable=False),
        sa.Column("discount_value", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="active", nullable=False),
        sa.Column("applied_order_number", sa.String(length=40), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["reward_id"], ["rewards.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reward_redemptions_id", "reward_redemptions", ["id"], unique=False)
    op.create_index("ix_reward_redemptions_customer_id", "reward_redemptions", ["customer_id"], unique=False)
    op.create_index("ix_reward_redemptions_reward_id", "reward_redemptions", ["reward_id"], unique=False)
    op.create_index("ix_reward_redemptions_code", "reward_redemptions", ["code"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_reward_redemptions_code", table_name="reward_redemptions")
    op.drop_index("ix_reward_redemptions_reward_id", table_name="reward_redemptions")
    op.drop_index("ix_reward_redemptions_customer_id", table_name="reward_redemptions")
    op.drop_index("ix_reward_redemptions_id", table_name="reward_redemptions")
    op.drop_table("reward_redemptions")
    op.drop_index("ix_rewards_id", table_name="rewards")
    op.drop_table("rewards")
    op.drop_column("orders", "reward_code")
    op.drop_column("orders", "discount_amount")
