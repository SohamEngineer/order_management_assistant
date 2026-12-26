"""Public category navigation."""

from fastapi import APIRouter
from app.api.deps import SessionDep
from app.schemas.menu import CategoryOut
from app.services.menu_admin import MenuAdminService

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("")
async def list_categories(session: SessionDep) -> dict[str, list[CategoryOut]]:
    return {"items": await MenuAdminService(session).categories(active_only=True)}
