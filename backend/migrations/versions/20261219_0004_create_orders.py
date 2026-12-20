"""create orders, order items, payments and status history

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-19
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# BIGINT in MariaDB. SQLite (used by the tests) only auto-increments INTEGER keys.
BigIntId = sa.BigInteger().with_variant(sa.Integer, "sqlite")
STATUSES = "'PENDING', 'CONFIRMED', 'PREPARING', 'READY', 'COMPLETED', 'CANCELLED', 'REJECTED'"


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
        "orders",
        pk(),
        sa.Column("order_number", sa.String(30), nullable=False),
        sa.Column("user_id", BigIntId, nullable=False),
        sa.Column("order_type", sa.String(20), nullable=False),
        sa.Column("table_number", sa.String(10), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="PENDING"),
        sa.Column("special_instructions", sa.String(500), nullable=True),
        sa.Column("subtotal_amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("tax_rate", sa.Numeric(5, 4), nullable=False),
        sa.Column("tax_amount", sa.Numeric(10, 2), nullable=False),
        sa.Column(
            "discount_amount", sa.Numeric(10, 2), nullable=False, server_default=sa.text("0.00")
        ),
        sa.Column("total_amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("currency", sa.CHAR(3), nullable=False),
        sa.Column("rejection_reason", sa.String(500), nullable=True),
        sa.Column("cancellation_reason", sa.String(500), nullable=True),
        sa.Column("cancelled_by", sa.String(20), nullable=True),
        sa.Column("placed_at", sa.DateTime(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
        sa.Column("ready_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(), nullable=True),
        sa.Column("rejected_at", sa.DateTime(), nullable=True),
        created_at(),
        updated_at(),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.CheckConstraint("order_type IN ('PICKUP', 'DINE_IN')", name="order_type"),
        sa.CheckConstraint(f"status IN ({STATUSES})", name="status"),
        sa.CheckConstraint("cancelled_by IN ('CUSTOMER', 'ADMIN')", name="cancelled_by"),
        sa.CheckConstraint("subtotal_amount >= 0", name="subtotal_amount"),
        sa.CheckConstraint("tax_rate BETWEEN 0 AND 1", name="tax_rate"),
        sa.CheckConstraint("tax_amount >= 0", name="tax_amount"),
        sa.CheckConstraint("discount_amount >= 0", name="discount_amount"),
        sa.CheckConstraint("total_amount >= 0", name="total_amount"),
        sa.CheckConstraint(
            "total_amount = ROUND(subtotal_amount + tax_amount - discount_amount, 2)",
            name="total",
        ),
        sa.UniqueConstraint("order_number"),
        mysql_engine="InnoDB",
    )
    op.create_index("ix_orders_user_placed", "orders", ["user_id", "placed_at"])
    op.create_index("ix_orders_status_placed", "orders", ["status", "placed_at"])
    op.create_index("ix_orders_placed_at", "orders", ["placed_at"])

    op.create_table(
        "order_items",
        pk(),
        sa.Column("order_id", BigIntId, nullable=False),
        sa.Column("menu_item_id", BigIntId, nullable=True),
        sa.Column("item_name", sa.String(150), nullable=False),
        sa.Column("unit_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("line_total", sa.Numeric(10, 2), nullable=False),
        created_at(),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["menu_item_id"], ["menu_items.id"], ondelete="SET NULL"),
        sa.CheckConstraint("unit_price > 0", name="unit_price"),
        sa.CheckConstraint("quantity BETWEEN 1 AND 20", name="quantity"),
        sa.CheckConstraint("line_total = ROUND(unit_price * quantity, 2)", name="line_total"),
        mysql_engine="InnoDB",
    )
    op.create_index("ix_order_items_order_id", "order_items", ["order_id"])
    op.create_index("ix_order_items_menu_item_id", "order_items", ["menu_item_id"])

    op.create_table(
        "payments",
        pk(),
        sa.Column("order_id", BigIntId, nullable=False),
        sa.Column("payment_method", sa.String(30), nullable=False),
        sa.Column("payment_status", sa.String(20), nullable=False, server_default="PENDING"),
        sa.Column("amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("currency", sa.CHAR(3), nullable=False),
        sa.Column("transaction_reference", sa.String(100), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("paid_at", sa.DateTime(), nullable=True),
        sa.Column("refunded_at", sa.DateTime(), nullable=True),
        created_at(),
        updated_at(),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="RESTRICT"),
        sa.CheckConstraint(
            "payment_method IN ('CASH_AT_COUNTER', 'SIMULATED_CARD')", name="payment_method"
        ),
        sa.CheckConstraint(
            "payment_status IN ('PENDING', 'PAID', 'REFUNDED', 'CANCELLED', 'FAILED')",
            name="payment_status",
        ),
        sa.CheckConstraint("amount >= 0", name="amount"),
        sa.UniqueConstraint("order_id"),
        sa.UniqueConstraint("transaction_reference"),
        mysql_engine="InnoDB",
    )

    op.create_table(
        "order_status_history",
        pk(),
        sa.Column("order_id", BigIntId, nullable=False),
        sa.Column("from_status", sa.String(20), nullable=True),
        sa.Column("to_status", sa.String(20), nullable=False),
        sa.Column("changed_by_user_id", BigIntId, nullable=True),
        sa.Column("changed_by_role", sa.String(20), nullable=False),
        sa.Column("note", sa.String(500), nullable=True),
        created_at(),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["changed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.CheckConstraint(f"to_status IN ({STATUSES})", name="to_status"),
        sa.CheckConstraint(
            "changed_by_role IN ('CUSTOMER', 'ADMIN', 'SYSTEM')", name="changed_by_role"
        ),
        mysql_engine="InnoDB",
    )
    op.create_index(
        "ix_order_status_history_order_created",
        "order_status_history",
        ["order_id", "created_at"],
    )


def downgrade() -> None:
    # Dropping a table also drops its indexes.
    op.drop_table("order_status_history")
    op.drop_table("payments")
    op.drop_table("order_items")
    op.drop_table("orders")
