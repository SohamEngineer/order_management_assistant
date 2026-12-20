"""create carts and cart items

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-19
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# BIGINT in MariaDB. SQLite (used by the tests) only auto-increments INTEGER keys.
BigIntId = sa.BigInteger().with_variant(sa.Integer, "sqlite")


def pk() -> sa.Column[Any]:
    return sa.Column("id", BigIntId, primary_key=True)


def created_at() -> sa.Column[Any]:
    return sa.Column(
        "created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
    )


def updated_at() -> sa.Column[Any]:
    # MariaDB refreshes the value on every UPDATE; SQLite has no ON UPDATE clause.
    default = "CURRENT_TIMESTAMP"
    if op.get_context().dialect.name in ("mysql", "mariadb"):
        default += " ON UPDATE CURRENT_TIMESTAMP"
    return sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text(default))


def upgrade() -> None:
    op.create_table(
        "carts",
        pk(),
        sa.Column("user_id", BigIntId, nullable=False),
        created_at(),
        updated_at(),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("user_id"),
        mysql_engine="InnoDB",
    )

    op.create_table(
        "cart_items",
        pk(),
        sa.Column("cart_id", BigIntId, nullable=False),
        sa.Column("menu_item_id", BigIntId, nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default=sa.text("1")),
        created_at(),
        updated_at(),
        sa.ForeignKeyConstraint(["cart_id"], ["carts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["menu_item_id"], ["menu_items.id"], ondelete="CASCADE"),
        sa.CheckConstraint("quantity BETWEEN 1 AND 20", name="quantity"),
        sa.UniqueConstraint("cart_id", "menu_item_id", name="uq_cart_items_cart_menu_item"),
        mysql_engine="InnoDB",
    )
    op.create_index("ix_cart_items_menu_item_id", "cart_items", ["menu_item_id"])


def downgrade() -> None:
    # Dropping a table also drops its indexes.
    op.drop_table("cart_items")
    op.drop_table("carts")
