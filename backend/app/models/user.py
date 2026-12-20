from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, String, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BigIntId, TimestampMixin, UTCDateTime, sql_in
from app.models.enums import UserRole

if TYPE_CHECKING:
    from app.models.cart import Cart
    from app.models.order import Order


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(sql_in("role", UserRole), name="role"),)

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    phone: Mapped[str | None] = mapped_column(String(20))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), server_default=UserRole.CUSTOMER.value)
    is_active: Mapped[bool] = mapped_column(server_default=true())
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    cart: Mapped[Cart | None] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    # "all" stops the ORM from blanking orders.user_id; the database blocks the delete.
    orders: Mapped[list[Order]] = relationship(back_populates="user", passive_deletes="all")
