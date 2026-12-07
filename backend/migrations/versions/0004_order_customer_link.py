"""Link orders to registered customers when authenticated.

Revision ID: 0004_order_customer_link
Revises: 0003_customer_game_center
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_order_customer_link"
down_revision = "0003_customer_game_center"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Batch mode supports SQLite development databases as well as PostgreSQL.
    with op.batch_alter_table("orders", recreate="auto") as batch_op:
        batch_op.add_column(sa.Column("customer_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_orders_customer_id_customers",
            "customers",
            ["customer_id"],
            ["id"],
        )
        batch_op.create_index("ix_orders_customer_id", ["customer_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("orders", recreate="auto") as batch_op:
        batch_op.drop_index("ix_orders_customer_id")
        batch_op.drop_constraint("fk_orders_customer_id_customers", type_="foreignkey")
        batch_op.drop_column("customer_id")
