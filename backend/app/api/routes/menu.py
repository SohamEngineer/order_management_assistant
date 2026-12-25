"""Public menu. No login is needed."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import MenuServiceDep
from app.schemas.common import Page
from app.schemas.menu import MenuItemOut

router = APIRouter(prefix="/menu", tags=["menu"])


@router.get("")
async def list_menu(
    service: MenuServiceDep,
    search: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> Page[MenuItemOut]:
    return await service.list_items(search=search, page=page, page_size=page_size)