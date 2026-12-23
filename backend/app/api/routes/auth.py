from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response, status

from app.api.deps import (
    AuthServiceDep,
    CurrentUser,
    SettingsDep,
    TokenServiceDep,
    check_origin,
)
from app.core.config import Settings
from app.core.errors import ErrorResponse, UnauthorizedError
from app.core.security import create_access_token
from app.db.base import utcnow
from app.models import User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    ProfileUpdate,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.services.token import IssuedToken

router = APIRouter(
    prefix="/auth",
    tags=["auth"],
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
)

REFRESH_COOKIE = "refresh_token"
COOKIE_PATH = "/api/v1/auth"  # the browser sends the cookie only to these endpoints
RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


def set_refresh_cookie(response: Response, token: IssuedToken, settings: Settings) -> None:
    # Without max_age the cookie disappears when the browser closes.
    max_age = int((token.expires_at - utcnow()).total_seconds()) if token.remember else None
    response.set_cookie(
        REFRESH_COOKIE,
        token.value,
        max_age=max_age,
        path=COOKIE_PATH,
        httponly=True,  # JavaScript cannot read it
        secure=settings.cookie_secure,
        samesite="lax",
    )


def token_response(user: User, settings: Settings) -> TokenResponse:
    lifetime = timedelta(minutes=settings.access_token_minutes)
    token = create_access_token(
        user.id, user.role, settings.jwt_secret_key.get_secret_value(), lifetime
    )
    return TokenResponse(
        access_token=token,
        expires_in=int(lifetime.total_seconds()),
        user=UserOut.model_validate(user),
    )


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=UserOut,
    responses={409: {"model": ErrorResponse}},
)
async def register(data: RegisterRequest, service: AuthServiceDep) -> User:
    return await service.register(data)


@router.post("/login")
async def login(
    data: LoginRequest,
    response: Response,
    service: AuthServiceDep,
    tokens: TokenServiceDep,
    settings: SettingsDep,
) -> TokenResponse:
    user = await service.authenticate(data.email, data.password)
    lifetime = timedelta(days=settings.refresh_token_days)
    issued = await tokens.start(user, remember=data.remember, lifetime=lifetime)
    set_refresh_cookie(response, issued, settings)
    return token_response(user, settings)


@router.post("/refresh", dependencies=[Depends(check_origin)])
async def refresh(
    response: Response,
    tokens: TokenServiceDep,
    settings: SettingsDep,
    refresh_token: RefreshCookie = None,
) -> TokenResponse:
    if refresh_token is None:
        raise UnauthorizedError("Sign in to continue.")
    user, issued = await tokens.rotate(refresh_token)
    set_refresh_cookie(response, issued, settings)
    return token_response(user, settings)


@router.post(
    "/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(check_origin)]
)
async def logout(
    response: Response, tokens: TokenServiceDep, refresh_token: RefreshCookie = None
) -> None:
    if refresh_token is not None:
        await tokens.end(refresh_token)
    response.delete_cookie(REFRESH_COOKIE, path=COOKIE_PATH)


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> User:
    return user


@router.patch("/me", response_model=UserOut)
async def update_me(data: ProfileUpdate, user: CurrentUser, service: AuthServiceDep) -> User:
    return await service.update_profile(user, data)


@router.post(
    "/change-password",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={409: {"model": ErrorResponse}},
)
async def change_password(
    data: ChangePasswordRequest,
    user: CurrentUser,
    service: AuthServiceDep,
    tokens: TokenServiceDep,
    refresh_token: RefreshCookie = None,
) -> None:
    await service.change_password(user, data)
    await tokens.end_other_sessions(user.id, refresh_token)
