"""create categories and menu items

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-19
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# BIGINT in MariaDB. SQLite (used by the tests) only auto-increments INTEGER keys.
BigIntId = sa.BigInteger().with_variant(sa.Integer, "sqlite")
TinyInt = sa.SmallInteger().with_variant(mysql.TINYINT(), "mysql", "mariadb")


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
        "categories",
        pk(),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False),
        sa.Column("description", sa.String(500), nullable=True),
        sa.Column("image_url", sa.String(500), nullable=True),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        created_at(),
        updated_at(),
        sa.CheckConstraint("display_order BETWEEN 0 AND 999", name="display_order"),
        sa.UniqueConstraint("name"),
        sa.UniqueConstraint("slug"),
        mysql_engine="InnoDB",
    )
    op.create_index("ix_categories_active_order", "categories", ["is_active", "display_order"])

    op.create_table(
        "menu_items",
        pk(),
        sa.Column("category_id", BigIntId, nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("slug", sa.String(170), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("image_url", sa.String(500), nullable=True),
        sa.Column("is_available", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_vegetarian", sa.Boolean(), nullable=True),
        sa.Column("is_vegan", sa.Boolean(), nullable=True),
        sa.Column("is_gluten_free", sa.Boolean(), nullable=True),
        sa.Column("spice_level", TinyInt, nullable=True),
        sa.Column("ingredients", sa.Text(), nullable=True),
        sa.Column("allergens", sa.String(500), nullable=True),
        sa.Column("dietary_info_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("dietary_verified_at", sa.DateTime(), nullable=True),
        sa.Column("preparation_time_minutes", sa.SmallInteger(), nullable=True),
        created_at(),
        updated_at(),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="RESTRICT"),
        sa.CheckConstraint("price > 0", name="price_positive"),
        sa.CheckConstraint("spice_level BETWEEN 0 AND 3", name="spice_level"),
        sa.CheckConstraint("preparation_time_minutes BETWEEN 1 AND 180", name="preparation_time"),
        sa.UniqueConstraint("name"),
        sa.UniqueConstraint("slug"),
        mysql_engine="InnoDB",
    )
    op.create_index("ix_menu_items_category_id", "menu_items", ["category_id"])
    op.create_index("ix_menu_items_visibility", "menu_items", ["is_active", "is_available"])
    op.create_index("ix_menu_items_price", "menu_items", ["price"])


def downgrade() -> None:
    # Dropping a table also drops its indexes.
    op.drop_table("menu_items")
    op.drop_table("categories")
