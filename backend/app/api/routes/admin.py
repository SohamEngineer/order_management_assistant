"""Everything under /admin requires the ADMIN role, set once on the router."""

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import require_admin
from app.core.errors import ErrorResponse

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
)


class AdminPing(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/ping")
async def ping() -> AdminPing:
    """Proves that the admin guard works. Real admin APIs arrive in Phase 4."""
    return AdminPing()
