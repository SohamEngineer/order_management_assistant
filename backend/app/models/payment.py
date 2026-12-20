from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CHAR, CheckConstraint, ForeignKey, Numeric, String, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BigIntId, TimestampMixin, UTCDateTime, sql_in
from app.models.enums import PaymentMethod, PaymentStatus

if TYPE_CHECKING:
    from app.models.order import Order


class Payment(TimestampMixin, Base):
    """A simulated payment. Never store card numbers, CVV codes or bank details."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(sql_in("payment_method", PaymentMethod), name="payment_method"),
        CheckConstraint(sql_in("payment_status", PaymentStatus), name="payment_status"),
        CheckConstraint("amount >= 0", name="amount"),
    )

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    order_id: Mapped[int] = mapped_column(
        BigIntId, ForeignKey("orders.id", ondelete="RESTRICT"), unique=True
    )
    payment_method: Mapped[str] = mapped_column(String(30))
    payment_status: Mapped[str] = mapped_column(
        String(20), server_default=PaymentStatus.PENDING.value
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(CHAR(3))
    transaction_reference: Mapped[str | None] = mapped_column(String(100), unique=True)
    is_simulated: Mapped[bool] = mapped_column(server_default=true())
    paid_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    refunded_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    order: Mapped[Order] = relationship(back_populates="payment")
