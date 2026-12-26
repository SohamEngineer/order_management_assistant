"""Administrative menu and category operations."""

import re
from datetime import UTC, datetime
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import ConflictError, NotFoundError
from app.models import Category, MenuItem
from app.schemas.menu import (
    AvailabilityUpdate,
    CategoryOut,
    CategoryStatusUpdate,
    CategoryUpdate,
    CategoryWrite,
    MenuItemUpdate,
    MenuItemWrite,
)


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "item"


class MenuAdminService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _unique_slug(self, model: type[Category] | type[MenuItem], name: str, current_id: int | None = None) -> str:
        base = slugify(name)
        candidate = base
        suffix = 2
        while True:
            query = select(model.id).where(model.slug == candidate)
            if current_id is not None:
                query = query.where(model.id != current_id)
            if await self.session.scalar(query) is None:
                return candidate
            candidate = f"{base}-{suffix}"
            suffix += 1

    async def categories(self, active_only: bool = False) -> list[CategoryOut]:
        query = select(Category).order_by(Category.display_order, Category.name, Category.id)
        if active_only:
            query = query.where(Category.is_active.is_(True))
        categories = (await self.session.scalars(query)).all()
        counts = await self.session.execute(
            select(MenuItem.category_id, func.count(MenuItem.id))
            .where(MenuItem.is_active.is_(True))
            .group_by(MenuItem.category_id)
        )
        count_map = dict(counts.all())
        return [CategoryOut.model_validate(c).model_copy(update={"item_count": count_map.get(c.id, 0)}) for c in categories]

    async def create_category(self, data: CategoryWrite) -> Category:
        category = Category(
            name=data.name, slug=await self._unique_slug(Category, data.name),
            description=data.description, image_url=data.image_url, display_order=data.display_order,
        )
        self.session.add(category)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("A category with that name already exists.") from exc
        await self.session.refresh(category)
        return category

    async def update_category(self, category_id: int, data: CategoryUpdate) -> Category:
        category = await self.session.get(Category, category_id)
        if category is None:
            raise NotFoundError("Category not found.")
        category.name, category.slug = data.name, await self._unique_slug(Category, data.name, category_id)
        category.description, category.image_url = data.description, data.image_url
        category.display_order, category.is_active = data.display_order, data.is_active
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("A category with that name already exists.") from exc
        await self.session.refresh(category)
        return category

    async def set_category_status(self, category_id: int, data: CategoryStatusUpdate) -> Category:
        category = await self.session.get(Category, category_id)
        if category is None:
            raise NotFoundError("Category not found.")
        category.is_active = data.is_active
        await self.session.commit()
        return category

    async def delete_category(self, category_id: int) -> None:
        category = await self.session.get(Category, category_id)
        if category is None:
            raise NotFoundError("Category not found.")
        if await self.session.scalar(select(MenuItem.id).where(MenuItem.category_id == category_id)) is not None:
            raise ConflictError("Category cannot be deleted while it contains menu items.")
        await self.session.delete(category)
        await self.session.commit()

    async def list_items(self, include_inactive: bool = True) -> Sequence[MenuItem]:
        query = select(MenuItem).options(selectinload(MenuItem.category)).order_by(MenuItem.name, MenuItem.id)
        if not include_inactive:
            query = query.where(MenuItem.is_active.is_(True))
        return (await self.session.scalars(query)).all()

    async def create_item(self, data: MenuItemWrite) -> MenuItem:
        if await self.session.get(Category, data.category_id) is None:
            raise NotFoundError("Category not found.")
        item = MenuItem(**data.model_dump(exclude={"name"}), name=data.name, slug=await self._unique_slug(MenuItem, data.name))
        self.session.add(item)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("A menu item with that name already exists.") from exc
        await self.session.refresh(item)
        await self.session.refresh(item, ["category"])
        return item

    async def update_item(self, item_id: int, data: MenuItemUpdate) -> MenuItem:
        item = await self.session.get(MenuItem, item_id)
        if item is None:
            raise NotFoundError("Menu item not found.")
        if await self.session.get(Category, data.category_id) is None:
            raise NotFoundError("Category not found.")
        old_ingredients = item.ingredients, item.allergens
        for key, value in data.model_dump().items():
            setattr(item, key, value)
        item.slug = await self._unique_slug(MenuItem, data.name, item_id)
        if old_ingredients != (data.ingredients, data.allergens) and not data.dietary_info_verified:
            item.dietary_info_verified = False
        if item.dietary_info_verified:
            item.dietary_verified_at = datetime.now(UTC)
        else:
            item.dietary_verified_at = None
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("A menu item with that name already exists.") from exc
        await self.session.refresh(item)
        await self.session.refresh(item, ["category"])
        return item

    async def deactivate_item(self, item_id: int) -> None:
        item = await self.session.get(MenuItem, item_id)
        if item is None:
            raise NotFoundError("Menu item not found.")
        item.is_active = False
        await self.session.commit()

    async def availability(self, item_id: int, data: AvailabilityUpdate) -> MenuItem:
        item = await self.session.get(MenuItem, item_id)
        if item is None:
            raise NotFoundError("Menu item not found.")
        item.is_available = data.is_available
        await self.session.commit()
        await self.session.refresh(item, ["category"])
        return item
