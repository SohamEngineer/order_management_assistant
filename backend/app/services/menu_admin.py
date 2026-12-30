"""Menu and category management. Every caller must already be an admin."""

import re
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.db.base import utcnow
from app.models import Category, MenuItem
from app.repositories.menu import MenuRepository
from app.schemas.menu import (
    AdminCategoryOut,
    AdminMenuFilters,
    CategoryUpdate,
    CategoryWrite,
    MenuItemUpdate,
    MenuItemWrite,
)

DIETARY_FIELDS = ("is_vegetarian", "is_vegan", "is_gluten_free", "ingredients", "allergens")


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "item"


class MenuAdminService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.menu = MenuRepository(session)

    # Categories

    async def list_categories(self) -> list[AdminCategoryOut]:
        rows = await self.menu.list_categories(only_active=False)
        return [AdminCategoryOut.from_row(category, count) for category, count in rows]

    async def create_category(self, data: CategoryWrite) -> AdminCategoryOut:
        slug = await self._unique_slug(Category, data.name)
        category = Category(**data.model_dump(), slug=slug)
        self.session.add(category)
        await self._commit("A category with that name already exists.", "category_name_exists")
        return await self._category_out(category)

    async def update_category(self, category_id: int, data: CategoryUpdate) -> AdminCategoryOut:
        category = await self._get_category(category_id)
        category.slug = await self._unique_slug(Category, data.name, category_id)
        for name, value in data.model_dump().items():
            setattr(category, name, value)
        await self._commit("A category with that name already exists.", "category_name_exists")
        return await self._category_out(category)

    async def set_category_status(self, category_id: int, is_active: bool) -> AdminCategoryOut:
        category = await self._get_category(category_id)
        category.is_active = is_active
        await self.session.commit()
        return await self._category_out(category)

    async def delete_category(self, category_id: int) -> None:
        category = await self._get_category(category_id)
        in_use = "This category still has menu items. Move them first, or hide the category."
        if await self.menu.count_items(category_id) > 0:
            raise ConflictError(in_use, code="category_in_use")
        await self.session.delete(category)
        # The database refuses too, if an item was added a moment ago.
        await self._commit(in_use, "category_in_use")

    # Menu items

    async def list_items(self, filters: AdminMenuFilters) -> Sequence[MenuItem]:
        return await self.menu.list_all(filters)

    async def get_item(self, item_id: int) -> MenuItem:
        item = await self.menu.get(item_id)
        if item is None:
            raise NotFoundError("Menu item not found.", code="menu_item_not_found")
        return item

    async def create_item(self, data: MenuItemWrite) -> MenuItem:
        await self._get_category(data.category_id)
        item = MenuItem(
            **data.model_dump(),
            slug=await self._unique_slug(MenuItem, data.name),
            dietary_verified_at=utcnow() if data.dietary_info_verified else None,
        )
        self.session.add(item)
        return await self._save_item(item)

    async def update_item(self, item_id: int, data: MenuItemUpdate) -> MenuItem:
        item = await self.get_item(item_id)
        await self._get_category(data.category_id)

        # Leaving out `dietary_info_verified` means "not verified", so changed details always
        # need a new confirmation. The date is only renewed when something was confirmed.
        changed = any(getattr(item, name) != getattr(data, name) for name in DIETARY_FIELDS)
        if not data.dietary_info_verified:
            item.dietary_verified_at = None
        elif changed or not item.dietary_info_verified:
            item.dietary_verified_at = utcnow()

        item.slug = await self._unique_slug(MenuItem, data.name, item_id)
        for name, value in data.model_dump().items():
            setattr(item, name, value)
        return await self._save_item(item)

    async def deactivate_item(self, item_id: int) -> None:
        item = await self.get_item(item_id)
        item.is_active = False
        await self.session.commit()

    async def set_availability(self, item_id: int, is_available: bool) -> MenuItem:
        item = await self.get_item(item_id)
        item.is_available = is_available
        return await self._save_item(item)

    # Helpers

    async def _get_category(self, category_id: int) -> Category:
        category = await self.session.get(Category, category_id)
        if category is None:
            raise NotFoundError("Category not found.", code="category_not_found")
        return category

    async def _category_out(self, category: Category) -> AdminCategoryOut:
        return AdminCategoryOut.from_row(category, await self.menu.count_items(category.id))

    async def _save_item(self, item: MenuItem) -> MenuItem:
        await self._commit("A menu item with that name already exists.", "menu_item_name_exists")
        # Read the timestamps and the category again: both may have changed.
        await self.session.refresh(item)
        await self.session.refresh(item, ["category"])
        return item

    async def _commit(self, conflict: str, code: str) -> None:
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError(conflict, code=code) from exc

    async def _unique_slug(
        self, model: type[Category] | type[MenuItem], name: str, current_id: int | None = None
    ) -> str:
        base = slugify(name)
        candidate = base
        suffix = 2
        while True:
            query = select(func.count()).select_from(model).where(model.slug == candidate)
            if current_id is not None:
                query = query.where(model.id != current_id)
            if not await self.session.scalar(query):
                return candidate
            candidate = f"{base}-{suffix}"
            suffix += 1
