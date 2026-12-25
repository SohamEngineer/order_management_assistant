"""Menu rules."""

import math

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.menu import MenuRepository
from app.schemas.common import Page
from app.schemas.menu import MenuItemOut


class MenuService:
    def __init__(self, session: AsyncSession) -> None:
        self.menu = MenuRepository(session)

    async def list_items(
        self, *, search: str | None, page: int, page_size: int
    ) -> Page[MenuItemOut]:
        search = search.strip() if search else None
        items, total = await self.menu.list_visible(
            search=search, limit=page_size, offset=(page - 1) * page_size
        )
        return Page[MenuItemOut](
            items=[MenuItemOut.model_validate(item) for item in items],
            page=page,
            page_size=page_size,
            total=total,
            total_pages=math.ceil(total / page_size),
        )