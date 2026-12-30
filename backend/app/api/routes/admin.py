"""Everything under /admin requires the ADMIN role, set once on the router."""

from collections.abc import Sequence
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, UploadFile, status
from pydantic import BaseModel

from app.api.deps import MenuAdminServiceDep, MenuImageServiceDep, require_admin
from app.core.errors import ErrorResponse
from app.models import MenuItem
from app.schemas.menu import (
    AdminCategoryOut,
    AdminMenuFilters,
    AdminMenuItemOut,
    AvailabilityUpdate,
    CategoryList,
    CategoryStatusUpdate,
    CategoryUpdate,
    CategoryWrite,
    MenuItemUpdate,
    MenuItemWrite,
)

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
    responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 409)},
)


class AdminPing(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/ping")
async def ping() -> AdminPing:
    """Proves that the admin guard works."""
    return AdminPing()


# Menu items


@router.get("/menu", response_model=list[AdminMenuItemOut])
async def list_items(
    service: MenuAdminServiceDep, filters: Annotated[AdminMenuFilters, Query()]
) -> Sequence[MenuItem]:
    return await service.list_items(filters)


@router.get("/menu/{item_id}", response_model=AdminMenuItemOut)
async def get_item(item_id: int, service: MenuAdminServiceDep) -> MenuItem:
    return await service.get_item(item_id)


@router.post("/menu", status_code=status.HTTP_201_CREATED, response_model=AdminMenuItemOut)
async def create_item(data: MenuItemWrite, service: MenuAdminServiceDep) -> MenuItem:
    return await service.create_item(data)


@router.put("/menu/{item_id}", response_model=AdminMenuItemOut)
async def update_item(item_id: int, data: MenuItemUpdate, service: MenuAdminServiceDep) -> MenuItem:
    return await service.update_item(item_id, data)


@router.delete("/menu/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deactivate_item(item_id: int, service: MenuAdminServiceDep) -> None:
    """Hides the item from customers. Old orders keep it."""
    await service.deactivate_item(item_id)


@router.patch("/menu/{item_id}/availability", response_model=AdminMenuItemOut)
async def set_availability(
    item_id: int, data: AvailabilityUpdate, service: MenuAdminServiceDep
) -> MenuItem:
    return await service.set_availability(item_id, data.is_available)


class MenuImageOut(BaseModel):
    id: int
    image_url: str | None


@router.post("/menu/{item_id}/image")
async def upload_menu_image(
    item_id: int, file: UploadFile, service: MenuImageServiceDep
) -> MenuImageOut:
    item = await service.replace(item_id, file)
    return MenuImageOut(id=item.id, image_url=item.image_url)


# Categories


@router.get("/categories")
async def list_categories(service: MenuAdminServiceDep) -> CategoryList[AdminCategoryOut]:
    return CategoryList(items=await service.list_categories())


@router.post("/categories", status_code=status.HTTP_201_CREATED)
async def create_category(data: CategoryWrite, service: MenuAdminServiceDep) -> AdminCategoryOut:
    return await service.create_category(data)


@router.put("/categories/{category_id}")
async def update_category(
    category_id: int, data: CategoryUpdate, service: MenuAdminServiceDep
) -> AdminCategoryOut:
    return await service.update_category(category_id, data)


@router.patch("/categories/{category_id}/status")
async def set_category_status(
    category_id: int, data: CategoryStatusUpdate, service: MenuAdminServiceDep
) -> AdminCategoryOut:
    return await service.set_category_status(category_id, data.is_active)


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(category_id: int, service: MenuAdminServiceDep) -> None:
    await service.delete_category(category_id)
