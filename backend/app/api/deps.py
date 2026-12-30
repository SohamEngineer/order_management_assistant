"""FastAPI dependencies: database session, services and authentication."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import (
    AccountInactiveError,
    ForbiddenError,
    ServiceUnavailableError,
    UnauthorizedError,
)
from app.core.security import read_access_token
from app.db.session import Database
from app.models import User
from app.models.enums import UserRole
from app.repositories.user import UserRepository
from app.services.auth import AuthService
from app.services.image_storage import ImageStorage
from app.services.menu import MenuService
from app.services.menu_admin import MenuAdminService
from app.services.menu_image import MenuImageService
from app.services.token import TokenService
from app.services.cart import CartService


def get_database(request: Request) -> Database:
    database: Database = request.app.state.database
    return database


DatabaseDep = Annotated[Database, Depends(get_database)]


async def get_session(database: DatabaseDep) -> AsyncIterator[AsyncSession]:
    async with database.session_factory() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


SettingsDep = Annotated[Settings, Depends(get_app_settings)]


def get_auth_service(session: SessionDep) -> AuthService:
    return AuthService(session)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def get_token_service(session: SessionDep) -> TokenService:
    return TokenService(session)


TokenServiceDep = Annotated[TokenService, Depends(get_token_service)]


def check_origin(request: Request, settings: SettingsDep) -> None:
    """Endpoints that act on the cookie alone refuse requests from other websites."""
    origin = request.headers.get("origin")
    if origin is not None and origin not in settings.cors_origins:
        raise ForbiddenError("This origin is not allowed.")


def get_image_storage(request: Request) -> ImageStorage:
    storage: ImageStorage | None = request.app.state.image_storage
    if storage is None:
        raise ServiceUnavailableError("Image upload is not set up on this server.")
    return storage


def get_menu_image_service(
    session: SessionDep, storage: Annotated[ImageStorage, Depends(get_image_storage)]
) -> MenuImageService:
    return MenuImageService(session, storage)


MenuImageServiceDep = Annotated[MenuImageService, Depends(get_menu_image_service)]

# auto_error=False lets us answer with our own error shape.
bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: SessionDep,
    settings: SettingsDep,
) -> User:
    user_id = None
    if credentials is not None:
        secret = settings.jwt_secret_key.get_secret_value()
        user_id = read_access_token(credentials.credentials, secret)
    user = await UserRepository(session).get(user_id) if user_id is not None else None
    if user is None:
        raise UnauthorizedError("Sign in to continue.")
    if not user.is_active:
        raise AccountInactiveError("This account has been deactivated.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def require_customer(user: CurrentUser) -> User:
    if user.role != UserRole.CUSTOMER:
        raise ForbiddenError("This action is for customers only.")
    return user


async def require_admin(user: CurrentUser) -> User:
    # The role comes from the database row, never from the token.
    if user.role != UserRole.ADMIN:
        raise ForbiddenError("This action is for administrators only.")
    return user


def get_menu_service(session: SessionDep) -> MenuService:
    return MenuService(session)


MenuServiceDep = Annotated[MenuService, Depends(get_menu_service)]


def get_menu_admin_service(session: SessionDep) -> MenuAdminService:
    return MenuAdminService(session)


MenuAdminServiceDep = Annotated[MenuAdminService, Depends(get_menu_admin_service)]

# Use this in a route to allow customers only. An admin gets 403.
CurrentCustomer = Annotated[User, Depends(require_customer)]


def get_cart_service(session: SessionDep, settings: SettingsDep) -> CartService:
    return CartService(session, settings)


CartServiceDep = Annotated[CartService, Depends(get_cart_service)]
