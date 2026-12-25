"""Database queries for the menu."""

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from app.models import Category, MenuItem
from app.schemas.menu import MenuFilters


class MenuRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_visible(self, filters: MenuFilters) -> tuple[Sequence[MenuItem], int]:
        # Customers only see active items in active categories.
        visible = (
            select(MenuItem)
            .join(MenuItem.category)
            .where(MenuItem.is_active.is_(True), Category.is_active.is_(True))
        )
        if filters.search:
            visible = visible.where(MenuItem.name.icontains(filters.search, autoescape=True))
        if filters.category_id is not None:
            visible = visible.where(MenuItem.category_id == filters.category_id)
        if filters.min_price is not None:
            visible = visible.where(MenuItem.price >= filters.min_price)
        if filters.max_price is not None:
            visible = visible.where(MenuItem.price <= filters.max_price)
        if filters.available_only:
            visible = visible.where(MenuItem.is_available.is_(True))

        # Dietary filters only trust information that an admin has verified.
        if filters.vegetarian or filters.vegan or filters.gluten_free:
            visible = visible.where(MenuItem.dietary_info_verified.is_(True))
        if filters.vegetarian:
            visible = visible.where(MenuItem.is_vegetarian.is_(True))
        if filters.vegan:
            visible = visible.where(MenuItem.is_vegan.is_(True))
        if filters.gluten_free:
            visible = visible.where(MenuItem.is_gluten_free.is_(True))

        total = await self.session.scalar(select(func.count()).select_from(visible.subquery()))

        query = (
            visible.options(contains_eager(MenuItem.category))
            .order_by(MenuItem.name, MenuItem.id)
            .limit(filters.page_size)
            .offset((filters.page - 1) * filters.page_size)
        )
        items = (await self.session.scalars(query)).all()
        return items, total or 0