"""Add customer accounts and daily game rewards.

Revision ID: 0003_customer_game_center
Revises: 0002_checkout_idempotency
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_customer_game_center"
down_revision = "0002_checkout_idempotency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=40), nullable=False),
        sa.Column("password_hash", sa.String(length=500), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=False),
        sa.Column("email", sa.String(length=180), nullable=True),
        sa.Column("points", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_customers_id", "customers", ["id"], unique=False)
    op.create_index("ix_customers_username", "customers", ["username"], unique=True)

    op.create_table(
        "point_transactions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("points", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(length=120), nullable=False),
        sa.Column("reference", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_point_transactions_customer_id", "point_transactions", ["customer_id"], unique=False)

    op.create_table(
        "game_activities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("game_key", sa.String(length=40), nullable=False),
        sa.Column("activity_date", sa.Date(), nullable=False),
        sa.Column("points_awarded", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("customer_id", "game_key", "activity_date", name="uq_customer_game_day"),
    )
    op.create_index("ix_game_activities_customer_id", "game_activities", ["customer_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_game_activities_customer_id", table_name="game_activities")
    op.drop_table("game_activities")
    op.drop_index("ix_point_transactions_customer_id", table_name="point_transactions")
    op.drop_table("point_transactions")
    op.drop_index("ix_customers_username", table_name="customers")
    op.drop_index("ix_customers_id", table_name="customers")
    op.drop_table("customers")
