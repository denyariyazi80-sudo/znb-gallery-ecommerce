"""Add inventory movement audit ledger.

Revision ID: 0011_inventory_movements
Revises: 0010_order_item_variant
"""
from alembic import op
import sqlalchemy as sa

revision = "0011_inventory_movements"
down_revision = "0010_order_item_variant"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "inventory_movements",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=True),
        sa.Column("variant_id", sa.Integer(), nullable=True),
        sa.Column("movement_type", sa.String(length=32), nullable=False),
        sa.Column("quantity_delta", sa.Integer(), nullable=False),
        sa.Column("stock_before", sa.Integer(), nullable=False),
        sa.Column("stock_after", sa.Integer(), nullable=False),
        sa.Column("reference_type", sa.String(length=40), nullable=True),
        sa.Column("reference_id", sa.String(length=100), nullable=True),
        sa.Column("idempotency_key", sa.String(length=120), nullable=True),
        sa.Column("notes", sa.String(length=500), nullable=False),
        sa.Column("created_by", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["variant_id"], ["product_variants.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_inventory_movement_idempotency"),
    )
    op.create_index("ix_inventory_movements_product_id", "inventory_movements", ["product_id"], unique=False)
    op.create_index("ix_inventory_movements_variant_id", "inventory_movements", ["variant_id"], unique=False)
    op.create_index("ix_inventory_movements_movement_type", "inventory_movements", ["movement_type"], unique=False)
    op.create_index("ix_inventory_movements_reference_id", "inventory_movements", ["reference_id"], unique=False)
    op.create_index("ix_inventory_movements_created_at", "inventory_movements", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_inventory_movements_created_at", table_name="inventory_movements")
    op.drop_index("ix_inventory_movements_reference_id", table_name="inventory_movements")
    op.drop_index("ix_inventory_movements_movement_type", table_name="inventory_movements")
    op.drop_index("ix_inventory_movements_variant_id", table_name="inventory_movements")
    op.drop_index("ix_inventory_movements_product_id", table_name="inventory_movements")
    op.drop_table("inventory_movements")
