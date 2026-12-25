"""Database queries for the menu."""

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from app.models import Category, MenuItem


class MenuRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_visible(
        self, *, search: str | None, limit: int, offset: int
    ) -> tuple[Sequence[MenuItem], int]:
        # Customers only see active items in active categories.
        visible = (
            select(MenuItem)
            .join(MenuItem.category)
            .where(MenuItem.is_active.is_(True), Category.is_active.is_(True))
        )
        if search:
            visible = visible.where(MenuItem.name.icontains(search, autoescape=True))

        total = await self.session.scalar(select(func.count()).select_from(visible.subquery()))

        query = (
            visible.options(contains_eager(MenuItem.category))
            .order_by(MenuItem.name, MenuItem.id)
            .limit(limit)
            .offset(offset)
        )
        items = (await self.session.scalars(query)).all()
        return items, total or 0