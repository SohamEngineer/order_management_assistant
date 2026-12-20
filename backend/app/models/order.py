from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CHAR, CheckConstraint, ForeignKey, Index, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import (
    Base,
    BigIntId,
    CreatedAtMixin,
    TimestampMixin,
    UTCDateTime,
    sql_in,
)
from app.models.enums import CancelledBy, ChangedByRole, OrderStatus, OrderType

if TYPE_CHECKING:
    from app.models.payment import Payment
    from app.models.user import User


class Order(TimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(sql_in("order_type", OrderType), name="order_type"),
        CheckConstraint(sql_in("status", OrderStatus), name="status"),
        CheckConstraint(sql_in("cancelled_by", CancelledBy), name="cancelled_by"),
        CheckConstraint("subtotal_amount >= 0", name="subtotal_amount"),
        CheckConstraint("tax_rate BETWEEN 0 AND 1", name="tax_rate"),
        CheckConstraint("tax_amount >= 0", name="tax_amount"),
        CheckConstraint("discount_amount >= 0", name="discount_amount"),
        CheckConstraint("total_amount >= 0", name="total_amount"),
        # ROUND keeps SQLite's floating point arithmetic from failing valid totals.
        CheckConstraint(
            "total_amount = ROUND(subtotal_amount + tax_amount - discount_amount, 2)",
            name="total",
        ),
        Index("ix_orders_user_placed", "user_id", "placed_at"),
        Index("ix_orders_status_placed", "status", "placed_at"),
        Index("ix_orders_placed_at", "placed_at"),
    )

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    order_number: Mapped[str] = mapped_column(String(30), unique=True)
    user_id: Mapped[int] = mapped_column(BigIntId, ForeignKey("users.id", ondelete="RESTRICT"))
    order_type: Mapped[str] = mapped_column(String(20))
    table_number: Mapped[str | None] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), server_default=OrderStatus.PENDING.value)
    special_instructions: Mapped[str | None] = mapped_column(String(500))
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 4))
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), server_default=text("0.00"))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(CHAR(3))
    rejection_reason: Mapped[str | None] = mapped_column(String(500))
    cancellation_reason: Mapped[str | None] = mapped_column(String(500))
    cancelled_by: Mapped[str | None] = mapped_column(String(20))
    placed_at: Mapped[datetime] = mapped_column(UTCDateTime)
    confirmed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    ready_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    rejected_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    user: Mapped[User] = relationship(back_populates="orders")
    items: Mapped[list[OrderItem]] = relationship(
        back_populates="order", cascade="all, delete-orphan", passive_deletes=True
    )
    payment: Mapped[Payment | None] = relationship(back_populates="order", passive_deletes="all")
    status_history: Mapped[list[OrderStatusHistory]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="OrderStatusHistory.id",
    )


class OrderItem(CreatedAtMixin, Base):
    """An order line with a snapshot of the name and price at order time."""

    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("unit_price > 0", name="unit_price"),
        CheckConstraint("quantity BETWEEN 1 AND 20", name="quantity"),
        CheckConstraint("line_total = ROUND(unit_price * quantity, 2)", name="line_total"),
    )

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    order_id: Mapped[int] = mapped_column(
        BigIntId, ForeignKey("orders.id", ondelete="CASCADE"), index=True
    )
    menu_item_id: Mapped[int | None] = mapped_column(
        BigIntId, ForeignKey("menu_items.id", ondelete="SET NULL"), index=True
    )
    item_name: Mapped[str] = mapped_column(String(150))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    quantity: Mapped[int]
    line_total: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    order: Mapped[Order] = relationship(back_populates="items")


class OrderStatusHistory(CreatedAtMixin, Base):
    """Append-only audit trail: rows are never updated or deleted by the application."""

    __tablename__ = "order_status_history"
    __table_args__ = (
        CheckConstraint(sql_in("to_status", OrderStatus), name="to_status"),
        CheckConstraint(sql_in("changed_by_role", ChangedByRole), name="changed_by_role"),
        Index("ix_order_status_history_order_created", "order_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    order_id: Mapped[int] = mapped_column(BigIntId, ForeignKey("orders.id", ondelete="CASCADE"))
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    changed_by_user_id: Mapped[int | None] = mapped_column(
        BigIntId, ForeignKey("users.id", ondelete="SET NULL")
    )
    changed_by_role: Mapped[str] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(String(500))

    order: Mapped[Order] = relationship(back_populates="status_history")
