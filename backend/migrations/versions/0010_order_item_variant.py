"""Link order items to exact product variants.

Revision ID: 0010_order_item_variant
Revises: 0009_product_variants
"""
from alembic import op
import sqlalchemy as sa

revision = "0010_order_item_variant"
down_revision = "0009_product_variants"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("order_items", sa.Column("variant_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_order_items_variant_id_product_variants",
        "order_items",
        "product_variants",
        ["variant_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_order_items_variant_id_product_variants", "order_items", type_="foreignkey")
    op.drop_column("order_items", "variant_id")
