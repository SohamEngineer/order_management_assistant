"""Menu rules."""

import math

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.repositories.menu import MenuRepository
from app.schemas.common import Page
from app.schemas.menu import CategoryOut, MenuFilters, MenuItemOut


class MenuService:
    def __init__(self, session: AsyncSession) -> None:
        self.menu = MenuRepository(session)

    async def list_items(self, filters: MenuFilters) -> Page[MenuItemOut]:
        items, total = await self.menu.list_visible(filters)
        return Page[MenuItemOut](
            items=[MenuItemOut.model_validate(item) for item in items],
            page=filters.page,
            page_size=filters.page_size,
            total=total,
            total_pages=math.ceil(total / filters.page_size),
        )

    async def get_visible(self, item_id: int) -> MenuItemOut:
        item = await self.menu.get_visible(item_id)
        if item is None:
            raise NotFoundError("Menu item not found.", code="menu_item_not_found")
        return MenuItemOut.model_validate(item)

    async def list_categories(self) -> list[CategoryOut]:
        rows = await self.menu.list_categories(only_active=True)
        return [CategoryOut.from_row(category, count) for category, count in rows]
