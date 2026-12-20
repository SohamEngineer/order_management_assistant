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
