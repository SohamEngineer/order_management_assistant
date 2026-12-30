"""Public menu. No login is needed."""

from typing import Annotated

from fastapi import APIRouter, Path, Query

from app.api.deps import MenuServiceDep
from app.schemas.common import Page
from app.schemas.menu import MenuFilters, MenuItemOut

router = APIRouter(prefix="/menu", tags=["menu"])


@router.get("")
async def list_menu(
    service: MenuServiceDep,
    filters: Annotated[MenuFilters, Query()],
) -> Page[MenuItemOut]:
    return await service.list_items(filters)


@router.get("/{item_id}")
async def get_menu_item(service: MenuServiceDep, item_id: int = Path(ge=1)) -> MenuItemOut:
    return await service.get_visible(item_id)
