"""Database queries for the menu."""

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager, joinedload

from app.models import Category, MenuItem
from app.schemas.menu import AdminMenuFilters, MenuFilters, MenuSort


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

        ordering = {
            MenuSort.NAME_ASC: (MenuItem.name, MenuItem.id),
            MenuSort.PRICE_ASC: (MenuItem.price, MenuItem.name, MenuItem.id),
            MenuSort.PRICE_DESC: (MenuItem.price.desc(), MenuItem.name, MenuItem.id),
            MenuSort.NEWEST: (MenuItem.created_at.desc(), MenuItem.id.desc()),
        }[filters.sort]
        query = (
            visible.options(contains_eager(MenuItem.category))
            .order_by(*ordering)
            .limit(filters.page_size)
            .offset((filters.page - 1) * filters.page_size)
        )
        items = (await self.session.scalars(query)).all()
        return items, total or 0

    async def get_visible(self, item_id: int) -> MenuItem | None:
        query = (
            select(MenuItem)
            .join(MenuItem.category)
            .where(
                MenuItem.id == item_id,
                MenuItem.is_active.is_(True),
                Category.is_active.is_(True),
            )
            .options(contains_eager(MenuItem.category))
        )
        return await self.session.scalar(query)

    async def list_all(self, filters: AdminMenuFilters) -> Sequence[MenuItem]:
        """Every item, also the hidden ones. For admins only."""
        query = select(MenuItem).options(joinedload(MenuItem.category))
        if filters.search:
            query = query.where(MenuItem.name.icontains(filters.search, autoescape=True))
        if filters.category_id is not None:
            query = query.where(MenuItem.category_id == filters.category_id)
        if filters.is_active is not None:
            query = query.where(MenuItem.is_active.is_(filters.is_active))
        if filters.is_available is not None:
            query = query.where(MenuItem.is_available.is_(filters.is_available))
        return (await self.session.scalars(query.order_by(MenuItem.name, MenuItem.id))).all()

    async def get(self, item_id: int) -> MenuItem | None:
        query = select(MenuItem).where(MenuItem.id == item_id)
        item: MenuItem | None = await self.session.scalar(
            query.options(joinedload(MenuItem.category))
        )
        return item

    async def list_categories(self, *, only_active: bool) -> Sequence[tuple[Category, int]]:
        """Each category with its number of items. Customers only see and count active ones."""
        count = select(func.count(MenuItem.id)).where(MenuItem.category_id == Category.id)
        if only_active:
            count = count.where(MenuItem.is_active.is_(True))
        query = select(Category, count.scalar_subquery())
        if only_active:
            query = query.where(Category.is_active.is_(True))
        query = query.order_by(Category.display_order, Category.name, Category.id)
        return [(category, items) for category, items in await self.session.execute(query)]

    async def count_items(self, category_id: int) -> int:
        """Hidden items count too: they also keep the category from being deleted."""
        query = select(func.count(MenuItem.id)).where(MenuItem.category_id == category_id)
        return await self.session.scalar(query) or 0
