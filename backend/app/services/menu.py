"""Menu rules."""

import math

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.menu import MenuRepository
from app.schemas.common import Page
from app.schemas.menu import MenuFilters, MenuItemOut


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