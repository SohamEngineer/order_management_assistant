"""Public category navigation. No login is needed."""

from fastapi import APIRouter

from app.api.deps import MenuServiceDep
from app.schemas.menu import CategoryList, CategoryOut

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("")
async def list_categories(service: MenuServiceDep) -> CategoryList[CategoryOut]:
    return CategoryList(items=await service.list_categories())
