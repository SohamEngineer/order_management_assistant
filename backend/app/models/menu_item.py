from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    SmallInteger,
    String,
    Text,
    false,
    true,
)
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BigIntId, TimestampMixin, UTCDateTime

if TYPE_CHECKING:
    from app.models.category import Category


class MenuItem(TimestampMixin, Base):
    __tablename__ = "menu_items"
    __table_args__ = (
        CheckConstraint("price > 0", name="price_positive"),
        CheckConstraint("spice_level BETWEEN 0 AND 3", name="spice_level"),
        CheckConstraint("preparation_time_minutes BETWEEN 1 AND 180", name="preparation_time"),
        Index("ix_menu_items_visibility", "is_active", "is_available"),
        Index("ix_menu_items_price", "price"),
    )

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    category_id: Mapped[int] = mapped_column(
        BigIntId, ForeignKey("categories.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(150), unique=True)
    slug: Mapped[str] = mapped_column(String(170), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    image_url: Mapped[str | None] = mapped_column(String(500))
    is_available: Mapped[bool] = mapped_column(server_default=true())
    is_active: Mapped[bool] = mapped_column(server_default=true())
    # None means "unknown", which is different from "no".
    is_vegetarian: Mapped[bool | None]
    is_vegan: Mapped[bool | None]
    is_gluten_free: Mapped[bool | None]
    spice_level: Mapped[int | None] = mapped_column(
        SmallInteger().with_variant(mysql.TINYINT(), "mysql", "mariadb")
    )
    ingredients: Mapped[str | None] = mapped_column(Text)
    allergens: Mapped[str | None] = mapped_column(String(500))
    dietary_info_verified: Mapped[bool] = mapped_column(server_default=false())
    dietary_verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    preparation_time_minutes: Mapped[int | None] = mapped_column(SmallInteger)

    category: Mapped[Category] = relationship(back_populates="items")
