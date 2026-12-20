# Phase 2 guide: database design

Type the files in the order below. Every code block is the **whole file**, so replace the old
contents completely. All paths are inside `order_management_assistant`.

Phase 2 adds no API endpoints. It builds the tables that the later APIs use.

## Step 1. Reset the old tables (do this first)

This **deletes the `orders` and `users` tables and every row in them**. It only works while the old
migration files still exist, so run it before deleting anything.

```powershell
cd D:\Project\proquro\order_management_assistant
```

```powershell
git switch -c phase-2-database
```

```powershell
docker compose up -d --wait mariadb
```

```powershell
cd backend
```

```powershell
.venv\Scripts\python.exe -m alembic downgrade base
```

## Step 2. Delete the old example code

```powershell
Remove-Item app\api\routes\orders.py, app\services\order.py, app\repositories\order.py, app\schemas\order.py, tests\test_orders.py, app\models\order.py, app\models\user.py, migrations\versions\20261125_0001_create_orders.py, migrations\versions\20261202_a781f6871e2f_create_users_table.py
```

`app\models\order.py` and `app\models\user.py` come back with new contents in step 4.

## Step 3. Update the shared files

### `backend/app/api/router.py` (replace)

```python
"""Versioned API router. Register new feature routers here."""

from fastapi import APIRouter

from app.core.errors import ErrorResponse

api_router = APIRouter(prefix="/api/v1", responses={422: {"model": ErrorResponse}})
```

### `backend/app/api/deps.py` (replace)

```python
"""FastAPI dependencies. Add authentication dependencies here."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import Database


def get_database(request: Request) -> Database:
    database: Database = request.app.state.database
    return database


DatabaseDep = Annotated[Database, Depends(get_database)]


async def get_session(database: DatabaseDep) -> AsyncIterator[AsyncSession]:
    async with database.session_factory() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]
```

### `backend/app/db/base.py` (replace)

```python
"""Declarative base and column helpers shared by all models."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, ClassVar

from sqlalchemy import BigInteger, DateTime, Integer, MetaData, func
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

# Deterministic constraint names keep Alembic migrations stable across databases.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

# BIGINT in MariaDB. SQLite (used by the tests) only auto-increments INTEGER keys.
BigIntId = BigInteger().with_variant(Integer, "sqlite")


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def sql_in(column: str, values: type[StrEnum]) -> str:
    """Build the text of a CHECK constraint: `column IN ('A', 'B')`."""
    allowed = ", ".join(f"'{member.value}'" for member in values)
    return f"{column} IN ({allowed})"


def utcnow() -> datetime:
    return datetime.now(UTC)


class UTCDateTime(TypeDecorator[datetime]):
    """Always returns timezone-aware UTC values (SQLite drops the timezone)."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Naive datetimes are not allowed; use timezone-aware values")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class CreatedAtMixin:
    # Load database-generated values right away: async code cannot lazy-load them later.
    __mapper_args__: ClassVar[dict[str, Any]] = {"eager_defaults": True}

    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime, server_default=func.current_timestamp()
    )


class TimestampMixin(CreatedAtMixin):
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, server_default=func.current_timestamp(), onupdate=func.current_timestamp()
    )
```

## Step 4. Models

### `backend/app/models/enums.py` (new)

```python
"""Allowed values for the text columns. Each one is also enforced by a CHECK constraint."""

from enum import StrEnum


class UserRole(StrEnum):
    CUSTOMER = "CUSTOMER"
    ADMIN = "ADMIN"


class OrderType(StrEnum):
    PICKUP = "PICKUP"
    DINE_IN = "DINE_IN"


class OrderStatus(StrEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    PREPARING = "PREPARING"
    READY = "READY"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


class CancelledBy(StrEnum):
    CUSTOMER = "CUSTOMER"
    ADMIN = "ADMIN"


class ChangedByRole(StrEnum):
    CUSTOMER = "CUSTOMER"
    ADMIN = "ADMIN"
    SYSTEM = "SYSTEM"


class PaymentMethod(StrEnum):
    CASH_AT_COUNTER = "CASH_AT_COUNTER"
    SIMULATED_CARD = "SIMULATED_CARD"


class PaymentStatus(StrEnum):
    PENDING = "PENDING"
    PAID = "PAID"
    REFUNDED = "REFUNDED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"
```

### `backend/app/models/user.py` (new)

```python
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
```

### `backend/app/models/category.py` (new)

```python
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Index, String, text, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BigIntId, TimestampMixin

if TYPE_CHECKING:
    from app.models.menu_item import MenuItem


class Category(TimestampMixin, Base):
    __tablename__ = "categories"
    __table_args__ = (
        CheckConstraint("display_order BETWEEN 0 AND 999", name="display_order"),
        Index("ix_categories_active_order", "is_active", "display_order"),
    )

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str | None] = mapped_column(String(500))
    image_url: Mapped[str | None] = mapped_column(String(500))
    display_order: Mapped[int] = mapped_column(server_default=text("0"))
    is_active: Mapped[bool] = mapped_column(server_default=true())

    items: Mapped[list[MenuItem]] = relationship(back_populates="category", passive_deletes="all")
```

### `backend/app/models/menu_item.py` (new)

```python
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
```

### `backend/app/models/cart.py` (new)

```python
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BigIntId, TimestampMixin

if TYPE_CHECKING:
    from app.models.menu_item import MenuItem
    from app.models.user import User


class Cart(TimestampMixin, Base):
    __tablename__ = "carts"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigIntId, ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )

    user: Mapped[User] = relationship(back_populates="cart")
    items: Mapped[list[CartItem]] = relationship(
        back_populates="cart", cascade="all, delete-orphan", passive_deletes=True
    )


class CartItem(TimestampMixin, Base):
    """A cart line. It stores no price: prices are always read from the menu."""

    __tablename__ = "cart_items"
    __table_args__ = (
        CheckConstraint("quantity BETWEEN 1 AND 20", name="quantity"),
        UniqueConstraint("cart_id", "menu_item_id", name="uq_cart_items_cart_menu_item"),
    )

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    cart_id: Mapped[int] = mapped_column(BigIntId, ForeignKey("carts.id", ondelete="CASCADE"))
    menu_item_id: Mapped[int] = mapped_column(
        BigIntId, ForeignKey("menu_items.id", ondelete="CASCADE"), index=True
    )
    quantity: Mapped[int] = mapped_column(server_default=text("1"))

    cart: Mapped[Cart] = relationship(back_populates="items")
    menu_item: Mapped[MenuItem] = relationship()
```

### `backend/app/models/order.py` (new)

```python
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
```

### `backend/app/models/payment.py` (new)

```python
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
```

### `backend/app/models/__init__.py` (replace)

```python
"""Importing this package registers every table on `Base.metadata`."""

from app.models.cart import Cart, CartItem
from app.models.category import Category
from app.models.menu_item import MenuItem
from app.models.order import Order, OrderItem, OrderStatusHistory
from app.models.payment import Payment
from app.models.user import User

__all__ = [
    "Cart",
    "CartItem",
    "Category",
    "MenuItem",
    "Order",
    "OrderItem",
    "OrderStatusHistory",
    "Payment",
    "User",
]
```

## Step 5. Migrations

These are written by hand, so do not run `alembic revision`.

### `backend/migrations/env.py` (replace)

```python
"""Alembic environment for the async SQLAlchemy engine."""

import asyncio
from logging.config import fileConfig
from typing import Any, Literal

from alembic import context
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app import models  # noqa: F401 - registers the tables on Base.metadata
from app.core.config import get_settings
from app.db.base import Base, UTCDateTime

config = context.config
if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def database_url() -> str:
    # Tests set "sqlalchemy.url" explicitly; everything else uses app settings.
    return config.get_main_option("sqlalchemy.url") or get_settings().database_url


def render_item(type_: str, obj: Any, autogen_context: Any) -> str | Literal[False]:
    """Keep generated migrations independent of application code."""
    if type_ == "type" and isinstance(obj, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    return False


def run_migrations_offline() -> None:
    context.configure(
        url=database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        render_item=render_item,
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_with_connection(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_item=render_item,
        # Keep migrations compatible with the configured database backend.
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    engine = create_async_engine(database_url(), poolclass=NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(run_with_connection)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
```

### `backend/migrations/versions/20261219_0001_create_users.py` (new)

```python
"""create users

Revision ID: 0001
Revises:
Create Date: 2026-12-19
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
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
        "users",
        pk(),
        sa.Column("full_name", sa.String(100), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(20), nullable=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="CUSTOMER"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_login_at", sa.DateTime(), nullable=True),
        created_at(),
        updated_at(),
        sa.CheckConstraint("role IN ('CUSTOMER', 'ADMIN')", name="role"),
        sa.UniqueConstraint("email"),
        mysql_engine="InnoDB",
    )


def downgrade() -> None:
    op.drop_table("users")
```

### `backend/migrations/versions/20261219_0002_create_menu.py` (new)

```python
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
```

### `backend/migrations/versions/20261219_0003_create_carts.py` (new)

```python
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
```

### `backend/migrations/versions/20261219_0004_create_orders.py` (new)

```python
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
```

Apply them, then confirm that the models and migrations agree:

```powershell
.venv\Scripts\python.exe -m alembic upgrade head
```

```powershell
.venv\Scripts\python.exe -m alembic check
```

The second command should end with `No new upgrade operations detected.`

## Step 6. Seed data and tests

### `backend/app/db/seed.py` (new)

```python
"""Development seed data. Run with: `python -m app.db.seed`. Safe to run more than once."""

import asyncio
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import Database
from app.models import Category, MenuItem, User

# Not a password hash, so nobody can log in as these users. Phase 3 adds real hashing.
NO_LOGIN = "!"

CUSTOMERS = [("Asha Example", "asha@example.com"), ("Ravi Example", "ravi@example.com")]

# category name, slug, items as (name, slug, price, is_vegetarian)
MENU = [
    (
        "Starters",
        "starters",
        [
            ("Tomato Soup", "tomato-soup", "4.50", True),
            ("Chicken Wings", "chicken-wings", "7.00", False),
        ],
    ),
    (
        "Mains",
        "mains",
        [
            ("Margherita Pizza", "margherita-pizza", "9.50", True),
            ("Grilled Chicken", "grilled-chicken", "12.00", False),
        ],
    ),
    ("Desserts", "desserts", [("Chocolate Brownie", "chocolate-brownie", "5.00", True)]),
    ("Beverages", "beverages", [("Fresh Lime Soda", "fresh-lime-soda", "2.50", True)]),
]


async def seed(session: AsyncSession) -> None:
    for full_name, email in CUSTOMERS:
        if await session.scalar(select(User.id).where(User.email == email)) is None:
            session.add(User(full_name=full_name, email=email, password_hash=NO_LOGIN))

    for position, (category_name, category_slug, items) in enumerate(MENU):
        category = await session.scalar(select(Category).where(Category.slug == category_slug))
        if category is None:
            category = Category(name=category_name, slug=category_slug, display_order=position)
            session.add(category)
            await session.flush()  # assigns category.id
        for name, slug, price, vegetarian in items:
            if await session.scalar(select(MenuItem.id).where(MenuItem.slug == slug)) is None:
                session.add(
                    MenuItem(
                        category_id=category.id,
                        name=name,
                        slug=slug,
                        price=Decimal(price),
                        is_vegetarian=vegetarian,
                    )
                )
    await session.commit()


async def main() -> None:
    settings = get_settings()
    if settings.environment == "production":
        raise SystemExit("Seed data is for development only.")
    database = Database(settings.database_url)
    try:
        async with database.session_factory() as session:
            await seed(session)
    finally:
        await database.dispose()
    print("Seed data loaded.")


if __name__ == "__main__":
    asyncio.run(main())
```

### `backend/tests/test_models.py` (new)

```python
"""Constraints and relationships, checked against the real migrations."""

import asyncio
from collections.abc import Awaitable, Callable
from decimal import Decimal
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import event, func, select
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.base import utcnow
from app.db.seed import seed
from app.db.session import Database
from app.models import (
    Cart,
    CartItem,
    Category,
    MenuItem,
    Order,
    OrderItem,
    OrderStatusHistory,
    User,
)

Scenario = Callable[[AsyncSession], Awaitable[None]]
Run = Callable[[Scenario], None]


def enable_foreign_keys(connection: Any, _record: Any) -> None:
    """SQLite ignores foreign keys unless each connection asks for them."""
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


@pytest.fixture
def run(database_url: str, alembic_config: Config) -> Run:
    """Run an async scenario against a freshly migrated and seeded database."""
    command.upgrade(alembic_config, "head")

    async def execute(scenario: Scenario) -> None:
        database = Database(database_url)
        event.listen(database.engine.sync_engine, "connect", enable_foreign_keys)
        try:
            async with database.session_factory() as session:
                await seed(session)
                await scenario(session)
        finally:
            await database.dispose()

    return lambda scenario: asyncio.run(execute(scenario))


async def first_ids(session: AsyncSession) -> tuple[int, int]:
    user_id = await session.scalar(select(User.id).order_by(User.id))
    item_id = await session.scalar(select(MenuItem.id).order_by(MenuItem.id))
    assert user_id is not None
    assert item_id is not None
    return user_id, item_id


def new_order(user_id: int, total: str = "10.50") -> Order:
    return Order(
        order_number="ORD-TEST-000001",
        user_id=user_id,
        order_type="PICKUP",
        subtotal_amount=Decimal("10.00"),
        tax_rate=Decimal("0.0500"),
        tax_amount=Decimal("0.50"),
        total_amount=Decimal(total),
        currency="USD",
        placed_at=utcnow(),
    )


def test_seed_can_run_twice(run: Run) -> None:
    async def scenario(session: AsyncSession) -> None:
        await seed(session)
        assert await session.scalar(select(func.count()).select_from(Category)) == 4
        assert await session.scalar(select(func.count()).select_from(MenuItem)) == 6
        assert await session.scalar(select(func.count()).select_from(User)) == 2

    run(scenario)


def test_one_cart_per_user(run: Run) -> None:
    async def scenario(session: AsyncSession) -> None:
        user_id, _ = await first_ids(session)
        session.add(Cart(user_id=user_id))
        await session.commit()
        session.add(Cart(user_id=user_id))
        with pytest.raises(IntegrityError):
            await session.commit()

    run(scenario)


@pytest.mark.parametrize("quantity", [0, 21])
def test_cart_quantity_limits(run: Run, quantity: int) -> None:
    async def scenario(session: AsyncSession) -> None:
        user_id, item_id = await first_ids(session)
        line = CartItem(menu_item_id=item_id, quantity=quantity)
        session.add(Cart(user_id=user_id, items=[line]))
        # SQLite and MariaDB raise different subclasses here, so match the constraint name.
        with pytest.raises(DBAPIError, match="ck_cart_items_quantity"):
            await session.commit()

    run(scenario)


def test_order_total_must_add_up(run: Run) -> None:
    async def scenario(session: AsyncSession) -> None:
        user_id, _ = await first_ids(session)
        session.add(new_order(user_id, total="99.00"))
        # SQLite and MariaDB raise different subclasses here, so match the constraint name.
        with pytest.raises(DBAPIError, match="ck_orders_total"):
            await session.commit()

    run(scenario)


def test_order_relationships_and_snapshots(run: Run) -> None:
    async def scenario(session: AsyncSession) -> None:
        user_id, item_id = await first_ids(session)
        order = new_order(user_id)
        order.items.append(
            OrderItem(
                menu_item_id=item_id,
                item_name="Tomato Soup",
                unit_price=Decimal("5.00"),
                quantity=2,
                line_total=Decimal("10.00"),
            )
        )
        order.status_history.append(
            OrderStatusHistory(to_status="PENDING", changed_by_role="SYSTEM")
        )
        session.add(order)
        await session.commit()

        # Deleting the menu item keeps the order line and its snapshot.
        await session.delete(await session.get_one(MenuItem, item_id))
        await session.commit()
        session.expunge_all()

        saved = await session.scalar(
            select(Order).options(selectinload(Order.items), selectinload(Order.status_history))
        )
        assert saved is not None
        assert saved.status == "PENDING"
        assert saved.items[0].menu_item_id is None
        assert saved.items[0].item_name == "Tomato Soup"
        assert len(saved.status_history) == 1

    run(scenario)


def test_user_with_orders_cannot_be_deleted(run: Run) -> None:
    async def scenario(session: AsyncSession) -> None:
        user_id, _ = await first_ids(session)
        session.add(new_order(user_id))
        await session.commit()
        await session.delete(await session.get_one(User, user_id))
        with pytest.raises(IntegrityError):
            await session.commit()

    run(scenario)


def test_category_with_items_cannot_be_deleted(run: Run) -> None:
    async def scenario(session: AsyncSession) -> None:
        category = await session.scalar(select(Category).where(Category.slug == "mains"))
        await session.delete(category)
        with pytest.raises(IntegrityError):
            await session.commit()

    run(scenario)
```

```powershell
.venv\Scripts\python.exe -m app.db.seed
```

```powershell
.venv\Scripts\python.exe -m pytest
```

Expect `22 passed`.

```powershell
.venv\Scripts\ruff.exe check .
```

```powershell
.venv\Scripts\python.exe -m mypy
```

## Step 7. Check that downgrade works

This empties the database again, so reload the seed data afterwards.

```powershell
.venv\Scripts\python.exe -m alembic downgrade base
```

```powershell
.venv\Scripts\python.exe -m alembic upgrade head
```

```powershell
.venv\Scripts\python.exe -m app.db.seed
```

## Step 8. Commit

```powershell
git add -A
```

```powershell
git commit -m "Add Phase 2 database schema, seed data and tests"
```

Then mark Phase 2 `TESTED` in the Feature Status Tracker (section 21.2 of
`PROJECT_DOCUMENTATION.md`) and update the table lists in `docs/database.md` and `docs/README.md`.

## Good to know for later phases

- MariaDB reports a broken `CHECK` rule as `OperationalError`, not `IntegrityError`. When you
  write APIs, validate input first and do not rely on catching `IntegrityError` for these rules.
- The seeded customers cannot log in. Password hashing arrives in Phase 3.
