"""Public menu. No login is needed."""

from typing import Annotated

from fastapi import APIRouter, Query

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
