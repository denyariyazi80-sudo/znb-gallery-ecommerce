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
    with op.batch_alter_table("order_items") as batch_op:
        batch_op.add_column(sa.Column("variant_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_order_items_variant_id_product_variants",
            "product_variants",
            ["variant_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("order_items") as batch_op:
        batch_op.drop_constraint("fk_order_items_variant_id_product_variants", type_="foreignkey")
        batch_op.drop_column("variant_id")
