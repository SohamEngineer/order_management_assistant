"""Versioned API router. Register new feature routers here."""

from fastapi import APIRouter

from app.api.routes import admin, auth, categories, menu
from app.core.errors import ErrorResponse
from app.api.routes import admin, auth, cart, categories, menu

api_router = APIRouter(prefix="/api/v1", responses={422: {"model": ErrorResponse}})
api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(menu.router)
api_router.include_router(categories.router)
api_router.include_router(cart.router)
