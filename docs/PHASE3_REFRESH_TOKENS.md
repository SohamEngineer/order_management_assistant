# Phase 3 add-on: access and refresh tokens

Use this with [PHASE3_GUIDE.md](PHASE3_GUIDE.md). Every block is the **whole file**. Where a file is
in both guides, type **only the version here**. Type the other files from the Phase 3 guide as
written there.

## How it works

| | Access token | Refresh token |
|---|---|---|
| What it is | Signed JWT | Long random string |
| Lifetime | 15 minutes | 7 days from sign in |
| Kept in the browser | JavaScript memory | `HttpOnly` cookie, scripts cannot read it |
| Kept on the server | Nothing | SHA-256 hash in `refresh_tokens` |
| Sent | `Authorization` header on every request | Only to `/api/v1/auth/*` |
| Can be revoked | No, it just expires | Yes |

1. **Sign in:** the API returns the access token and sets the refresh cookie.
2. **Access token expires:** a request gets `401`, the frontend calls `/auth/refresh`, then repeats
   the request. The user notices nothing.
3. **Rotation:** every refresh gives a new refresh token. The old one stops working.
4. **Theft check:** if an old refresh token is used again, the whole session is revoked.
5. **Sign out** revokes the session. **Password change** signs out every other browser.

New endpoints: `POST /api/v1/auth/refresh` and `POST /api/v1/auth/logout`.

## Before you start

- "Keep me signed in" unchecked means the cookie is removed when the browser closes.
- Open the app at `http://localhost:3000`, not `http://127.0.0.1:3000`. With the second address
  the browser will not send the cookie to the API on `localhost`.
- You do not need new libraries or new `.env` values.

## Step 1. Backend: settings and security

### `backend/app/core/config.py` (replaces the Phase 3 guide version)

```python
"""Application settings, loaded from environment variables and `backend/.env`."""

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Order Management Assistant API"
    environment: Literal["local", "test", "staging", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: str = "mysql+asyncmy://restaurant_app:change-me@127.0.0.1:3307/restaurant_db"
    # NoDecode: accept a comma separated string instead of requiring JSON.
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    # Unset means "enabled everywhere except production".
    docs_enabled: bool | None = None
    # Signs the login tokens. At least 32 characters. Never commit the real value.
    jwt_secret_key: SecretStr = SecretStr("")
    access_token_minutes: int = 15
    refresh_token_days: int = 7

    @field_validator("database_url")
    @classmethod
    def use_async_mariadb_driver(cls, value: str) -> str:
        """Normalize plain MariaDB/MySQL URLs to SQLAlchemy's async driver."""
        for prefix in ("mariadb://", "mysql://"):
            if value.startswith(prefix):
                return "mysql+asyncmy://" + value.removeprefix(prefix)
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip().rstrip("/") for origin in value.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def reject_unsafe_production_config(self) -> Self:
        if self.environment == "production":
            if not self.database_url.startswith(("mysql+asyncmy://", "mariadb+asyncmy://")):
                raise ValueError("DATABASE_URL must use the MariaDB async driver in production")
            if "*" in self.cors_origins:
                raise ValueError("CORS_ORIGINS must not contain '*' in production")
        return self

    @model_validator(mode="after")
    def require_strong_jwt_secret(self) -> Self:
        secret = self.jwt_secret_key.get_secret_value()
        if not secret and self.environment in ("local", "test"):
            # A random key for development: everyone is signed out when the server restarts.
            self.jwt_secret_key = SecretStr(secrets.token_urlsafe(48))
        elif len(secret) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters long")
        return self

    @property
    def cookie_secure(self) -> bool:
        # Secure cookies need HTTPS, which local development does not have.
        return self.environment in ("staging", "production")

    @property
    def show_docs(self) -> bool:
        if self.docs_enabled is None:
            return self.environment != "production"
        return self.docs_enabled

    @property
    def json_logs(self) -> bool:
        return self.environment in ("staging", "production")


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

### `backend/app/core/security.py` (replaces the Phase 3 guide version)

```python
"""Password hashing, access tokens and refresh tokens."""

import hashlib
import secrets
from datetime import timedelta

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

from app.db.base import utcnow

ALGORITHM = "HS256"

_password_hash = PasswordHash.recommended()  # Argon2id
# Verified when the email is unknown, so both failures take about the same time.
DUMMY_HASH = _password_hash.hash("not-a-real-password")


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hash.verify(password, password_hash)
    except UnknownHashError:  # for example the seeded users, who cannot log in
        return False


def create_access_token(user_id: int, role: str, secret: str, lifetime: timedelta) -> str:
    now = utcnow()
    claims = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + lifetime,
    }
    return jwt.encode(claims, secret, algorithm=ALGORITHM)


def read_access_token(token: str, secret: str) -> int | None:
    """Return the user id, or None if the token is invalid, expired or of the wrong type."""
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp", "iat", "type"]},
        )
        if claims["type"] != "access":
            return None
        return int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None


def new_refresh_token() -> str:
    """A long random string. It carries no data; the database says what it is for."""
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    # A plain fast hash is enough here: the token is random, unlike a password.
    return hashlib.sha256(token.encode()).hexdigest()
```

### `backend/app/main.py` (replaces the Phase 3 guide version)

```python
"""Application factory. Run with: `uvicorn app.main:create_app --factory`."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.api.routes import health
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.db.session import Database


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, json_logs=settings.json_logs)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database = Database(settings.database_url)
        app.state.database = database
        try:
            yield
        finally:
            await database.dispose()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
        # Interactive docs at /docs locally; DOCS_ENABLED overrides, production defaults to off.
        docs_url="/docs" if settings.show_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.show_docs else None,
    )
    app.state.settings = settings
    register_exception_handlers(app)

    # The last middleware added is the outermost: CORS must wrap the error handling
    # so that browsers can also read 500 responses.
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,  # lets the browser send the refresh cookie
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    app.include_router(health.router)
    app.include_router(api_router)
    return app
```

## Step 2. Table and migration

### `backend/app/models/refresh_token.py` (new)

```python
from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, BigIntId, CreatedAtMixin, UTCDateTime


class RefreshToken(CreatedAtMixin, Base):
    """One row per refresh token. Only a hash is stored, never the token itself."""

    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(BigIntId, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigIntId, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    # All tokens that came from one sign in share a family, so they can be revoked together.
    family_id: Mapped[str] = mapped_column(String(32), index=True)
    remember: Mapped[bool]
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
```

### `backend/app/models/__init__.py` (replace)

```python
"""Importing this package registers every table on `Base.metadata`."""

from app.models.cart import Cart, CartItem
from app.models.category import Category
from app.models.menu_item import MenuItem
from app.models.order import Order, OrderItem, OrderStatusHistory
from app.models.payment import Payment
from app.models.refresh_token import RefreshToken
from app.models.user import User

__all__ = [
    "Cart",
    "CartItem",
    "Category",
    "MenuItem",
    "Order",
    "OrderItem",
    "OrderStatusHistory",
    "Payment",
    "RefreshToken",
    "User",
]
```

### `backend/migrations/versions/20261220_0005_create_refresh_tokens.py` (new)

```python
"""create refresh tokens

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-20
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# BIGINT in MariaDB. SQLite (used by the tests) only auto-increments INTEGER keys.
BigIntId = sa.BigInteger().with_variant(sa.Integer, "sqlite")


def upgrade() -> None:
    op.create_table(
        "refresh_tokens",
        sa.Column("id", BigIntId, primary_key=True),
        sa.Column("user_id", BigIntId, nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("family_id", sa.String(32), nullable=False),
        sa.Column("remember", sa.Boolean(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("used_at", sa.DateTime(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("token_hash"),
        mysql_engine="InnoDB",
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])


def downgrade() -> None:
    # Dropping a table also drops its indexes.
    op.drop_table("refresh_tokens")
```

## Step 3. Repository, schemas and service

### `backend/app/repositories/refresh_token.py` (new)

```python
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RefreshToken


class RefreshTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_hash(self, token_hash: str, *, lock: bool = False) -> RefreshToken | None:
        query = select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        if lock:  # two requests must not both use the same token
            query = query.with_for_update()
        row: RefreshToken | None = await self.session.scalar(query)
        return row

    def add(self, row: RefreshToken) -> None:
        self.session.add(row)

    async def revoke_family(self, family_id: str, now: datetime) -> None:
        await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )

    async def revoke_all_for_user(
        self, user_id: int, now: datetime, keep_family: str | None = None
    ) -> None:
        query = update(RefreshToken).where(
            RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)
        )
        if keep_family is not None:
            query = query.where(RefreshToken.family_id != keep_family)
        await self.session.execute(query.values(revoked_at=now))
```

### `backend/app/schemas/auth.py` (replaces the Phase 3 guide version)

```python
"""Request and response bodies for authentication."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)


def _blank_to_none(value: object) -> object:
    if isinstance(value, str):
        return value.strip() or None
    return value


Email = Annotated[EmailStr, Field(max_length=255), AfterValidator(str.lower)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
Phone = Annotated[str, StringConstraints(max_length=20, pattern=r"^\+?[0-9 -]*[0-9][0-9 -]*$")]
OptionalPhone = Annotated[Phone | None, BeforeValidator(_blank_to_none)]
NewPassword = Annotated[str, StringConstraints(min_length=8, max_length=128)]
GivenPassword = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class StrictRequest(BaseModel):
    """Unknown fields, such as `role`, are rejected."""

    model_config = ConfigDict(extra="forbid")


class RegisterRequest(StrictRequest):
    full_name: FullName
    email: Email
    password: NewPassword
    phone: OptionalPhone = None


class LoginRequest(StrictRequest):
    email: Email
    password: GivenPassword
    remember: bool = False


class ProfileUpdate(StrictRequest):
    """Only the fields that are sent are changed."""

    full_name: FullName = ""  # the default is never used: see `model_fields_set`
    phone: OptionalPhone = None


class ChangePasswordRequest(StrictRequest):
    current_password: GivenPassword
    new_password: NewPassword


class UserOut(BaseModel):
    """What a user may see about their own account. Never includes the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    phone: str | None
    role: str
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int
    user: UserOut
```

### `backend/app/services/token.py` (new)

```python
"""Refresh token rules: rotation, reuse detection and revocation."""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import UnauthorizedError
from app.core.security import hash_token, new_refresh_token
from app.db.base import utcnow
from app.models import RefreshToken, User
from app.repositories.refresh_token import RefreshTokenRepository
from app.repositories.user import UserRepository


@dataclass
class IssuedToken:
    value: str  # goes to the browser; the database only keeps its hash
    expires_at: datetime
    remember: bool


class TokenService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.tokens = RefreshTokenRepository(session)
        self.users = UserRepository(session)

    def _issue(
        self, user_id: int, family_id: str, expires_at: datetime, remember: bool
    ) -> IssuedToken:
        value = new_refresh_token()
        self.tokens.add(
            RefreshToken(
                user_id=user_id,
                token_hash=hash_token(value),
                family_id=family_id,
                expires_at=expires_at,
                remember=remember,
            )
        )
        return IssuedToken(value, expires_at, remember)

    async def start(self, user: User, *, remember: bool, lifetime: timedelta) -> IssuedToken:
        """A new sign in starts a new family."""
        issued = self._issue(user.id, uuid.uuid4().hex, utcnow() + lifetime, remember)
        await self.session.commit()
        return issued

    async def rotate(self, value: str) -> tuple[User, IssuedToken]:
        """Exchange a refresh token for a new one. Each token works only once."""
        now = utcnow()
        row = await self.tokens.get_by_hash(hash_token(value), lock=True)
        if row is None or row.revoked_at is not None or row.expires_at <= now:
            raise UnauthorizedError("Sign in again.")
        if row.used_at is not None:
            # A used token came back, so someone has a copy: end the whole family.
            await self.tokens.revoke_family(row.family_id, now)
            await self.session.commit()
            raise UnauthorizedError("Sign in again.")
        user = await self.users.get(row.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("Sign in again.")
        row.used_at = now
        # The expiry is inherited, so a session cannot be extended for ever.
        issued = self._issue(user.id, row.family_id, row.expires_at, row.remember)
        await self.session.commit()
        return user, issued

    async def end(self, value: str) -> None:
        """Sign out: revoke this session."""
        row = await self.tokens.get_by_hash(hash_token(value))
        if row is not None:
            await self.tokens.revoke_family(row.family_id, utcnow())
            await self.session.commit()

    async def end_other_sessions(self, user_id: int, current: str | None) -> None:
        """After a password change: sign out every other browser."""
        row = await self.tokens.get_by_hash(hash_token(current)) if current else None
        keep = row.family_id if row and row.user_id == user_id else None
        await self.tokens.revoke_all_for_user(user_id, utcnow(), keep_family=keep)
        await self.session.commit()
```

## Step 4. API

### `backend/app/api/deps.py` (replaces the Phase 3 guide version)

```python
"""FastAPI dependencies: database session, services and authentication."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AccountInactiveError, ForbiddenError, UnauthorizedError
from app.core.security import read_access_token
from app.db.session import Database
from app.models import User
from app.models.enums import UserRole
from app.repositories.user import UserRepository
from app.services.auth import AuthService
from app.services.token import TokenService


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
```

### `backend/app/api/routes/auth.py` (replaces the Phase 3 guide version)

```python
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
```

## Step 5. Backend tests

In `backend/tests/test_auth.py`, change one line:

```python
assert body["expires_in"] == 900  # was 3600
```

### `backend/tests/test_refresh.py` (new)

```python
"""Refresh tokens: cookie, rotation, reuse detection, sign out and password change."""

from typing import Any

from fastapi.testclient import TestClient

from tests.test_auth import ACCOUNT, LOGIN, code, sign_in

REFRESH = "/api/v1/auth/refresh"
COOKIE = "refresh_token"


def cookie(client: TestClient) -> str:
    value = client.cookies.get(COOKIE)
    assert value is not None
    return value


def use_cookie(client: TestClient, value: str) -> None:
    client.cookies.clear()
    client.cookies.set(COOKIE, value)


def login(client: TestClient, **extra: Any) -> Any:
    client.post("/api/v1/auth/register", json=ACCOUNT)
    return client.post("/api/v1/auth/login", json={**LOGIN, **extra})


def test_login_sets_a_protected_cookie(client: TestClient) -> None:
    response = login(client, remember=True)

    header = response.headers["set-cookie"].lower()
    assert "httponly" in header
    assert "samesite=lax" in header
    assert "path=/api/v1/auth" in header
    assert "max-age" in header
    assert cookie(client) not in response.text
    assert response.json()["expires_in"] == 900


def test_without_remember_the_cookie_ends_with_the_browser(client: TestClient) -> None:
    assert "max-age" not in login(client).headers["set-cookie"].lower()


def test_refresh_gives_a_new_access_token_and_cookie(client: TestClient) -> None:
    login(client)
    first = cookie(client)

    response = client.post(REFRESH)

    assert response.status_code == 200
    assert cookie(client) != first
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200


def test_reusing_an_old_refresh_token_ends_the_session(client: TestClient) -> None:
    login(client)
    stolen = cookie(client)
    client.post(REFRESH)
    newest = cookie(client)

    use_cookie(client, stolen)
    assert client.post(REFRESH).status_code == 401

    use_cookie(client, newest)
    assert client.post(REFRESH).status_code == 401


def test_refresh_needs_a_valid_cookie(client: TestClient) -> None:
    assert code(client.post(REFRESH)) == "unauthorized"
    use_cookie(client, "made-up")
    assert code(client.post(REFRESH)) == "unauthorized"


def test_refresh_refuses_other_websites(client: TestClient) -> None:
    login(client)

    response = client.post(REFRESH, headers={"Origin": "http://evil.example"})

    assert response.status_code == 403


def test_logout_revokes_the_refresh_token(client: TestClient) -> None:
    login(client)
    old = cookie(client)

    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.cookies.get(COOKIE) is None

    use_cookie(client, old)
    assert client.post(REFRESH).status_code == 401


def test_password_change_signs_out_other_browsers_only(client: TestClient) -> None:
    headers = sign_in(client)
    other_browser = cookie(client)
    client.post("/api/v1/auth/login", json=LOGIN)
    this_browser = cookie(client)

    body = {"current_password": ACCOUNT["password"], "new_password": "a-brand-new-password"}
    client.post("/api/v1/auth/change-password", headers=headers, json=body)

    use_cookie(client, other_browser)
    assert client.post(REFRESH).status_code == 401
    use_cookie(client, this_browser)
    assert client.post(REFRESH).status_code == 200
```

Run these in the `backend` folder:

```powershell
.venv\Scripts\python.exe -m alembic upgrade head
```

```powershell
.venv\Scripts\python.exe -m alembic check
```

```powershell
.venv\Scripts\python.exe -m pytest
```

Expect `50 passed`.

## Step 6. Frontend

### `frontend/lib/auth-token.ts` (replaces the Phase 3 guide version)

```ts
/**
 * The access token is kept in memory only, so it is gone after a reload. The refresh
 * token is in an HttpOnly cookie that scripts cannot read, and it gets a new one.
 */
let accessToken: string | null = null;

export const getToken = () => accessToken;

export function setToken(token: string) {
  accessToken = token;
}

export function clearToken() {
  accessToken = null;
}
```

### `frontend/lib/api.ts` (replaces the Phase 3 guide version)

```ts
import axios, { isAxiosError, type InternalAxiosRequestConfig } from "axios";

import { clearToken, getToken, setToken } from "@/lib/auth-token";

/**
 * Backend origin as the browser sees it, e.g. http://localhost:8000 (no trailing slash).
 * Set NEXT_PUBLIC_API_BASE_URL in .env.local; see .env.example.
 */
export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

/** Versioned API prefix for feature endpoints, e.g. `${API_PREFIX}/orders`. */
export const API_PREFIX = "/api/v1";

/** Fired when the session cannot be renewed, so the app can sign the user out. */
export const SESSION_EXPIRED_EVENT = "auth:session-expired";

/** The one HTTP client for the backend. Feature services import this, never axios directly. */
export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10_000,
  headers: { Accept: "application/json" },
  withCredentials: true, // sends the refresh cookie
});

const REFRESH_PATH = `${API_PREFIX}/auth/refresh`;

export type Session<User> = { access_token: string; user: User };

let refreshing: Promise<unknown> | null = null;

/** A refresh token works once, so two browser tabs must take turns. */
function oneTabAtATime<T>(work: () => Promise<T>): Promise<T> {
  const locks = typeof navigator === "undefined" ? undefined : navigator.locks;
  return locks ? (locks.request("auth-refresh", work) as Promise<T>) : work();
}

/** Gets a new access token. Calls made at the same time share one request. */
export function refreshSession<User>(): Promise<Session<User>> {
  refreshing ??= oneTabAtATime(async () => {
    const { data } = await api.post<Session<User>>(REFRESH_PATH);
    setToken(data.access_token);
    return data;
  }).finally(() => {
    refreshing = null;
  });
  return refreshing as Promise<Session<User>>;
}

api.interceptors.request.use((request) => {
  const token = getToken();
  if (token) request.headers.set("Authorization", `Bearer ${token}`);
  return request;
});

type Retryable = InternalAxiosRequestConfig & { retried?: boolean };

api.interceptors.response.use(undefined, async (error: unknown) => {
  // A wrong password is also a 401, so only an "unauthorized" code means "token expired".
  if (
    !isAxiosError<{ error?: { code?: string } }>(error) ||
    error.response?.status !== 401 ||
    error.response.data?.error?.code !== "unauthorized"
  ) {
    throw error;
  }
  const request = error.config as Retryable | undefined;
  if (!request || request.retried || request.url === REFRESH_PATH) throw error;

  try {
    await refreshSession();
  } catch {
    clearToken();
    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
    throw error;
  }
  request.retried = true;
  return api(request); // the request interceptor adds the new token
});
```

### `frontend/services/auth.ts` (replaces the Phase 3 guide version)

```ts
/** All authentication requests. Components never call the API directly. */
import { isAxiosError } from "axios";

import { api, API_PREFIX, refreshSession, type Session } from "@/lib/api";

export type FieldErrors = Partial<Record<string, string>>;

export class AuthError extends Error {
  constructor(
    message: string,
    readonly fieldErrors: FieldErrors = {},
  ) {
    super(message);
    this.name = "AuthError";
  }
}

export type User = {
  id: number;
  full_name: string;
  email: string;
  phone: string | null;
  role: "CUSTOMER" | "ADMIN";
};

export type Credentials = { email: string; password: string; remember: boolean };
export type NewAccount = { name: string; email: string; password: string };
export type Profile = { full_name: string; phone: string };
export type PasswordChange = { current_password: string; new_password: string };

type ErrorBody = {
  error?: { code: string; message: string; details?: { field: string; message: string }[] };
};

/** The API calls it `full_name`; the signup form calls it `name`. */
const FORM_FIELDS: Record<string, string> = { full_name: "name" };

/** Turns a failed request into a message the forms can show. */
export function toAuthError(error: unknown, formFields = FORM_FIELDS): AuthError {
  if (!isAxiosError<ErrorBody>(error) || !error.response?.data?.error) {
    return new AuthError("The server could not be reached. Please try again.");
  }
  const { code, message, details = [] } = error.response.data.error;
  const fields: FieldErrors = {};
  for (const detail of details) fields[formFields[detail.field] ?? detail.field] = detail.message;
  if (code === "email_already_registered") fields.email = "Already in use.";
  return new AuthError(message, fields);
}

async function send<T>(request: () => Promise<{ data: T }>, formFields?: Record<string, string>) {
  try {
    return (await request()).data;
  } catch (error) {
    throw toAuthError(error, formFields);
  }
}

export async function signup({ name, email, password }: NewAccount): Promise<void> {
  await send(() => api.post(`${API_PREFIX}/auth/register`, { full_name: name, email, password }));
}

export async function requestToken({ email, password, remember }: Credentials) {
  return send(() =>
    api.post<Session<User>>(`${API_PREFIX}/auth/login`, { email, password, remember }),
  );
}

/** Signs back in with the refresh cookie, for example after a reload. */
export async function restoreSession(): Promise<User | null> {
  try {
    return (await refreshSession<User>()).user;
  } catch {
    return null;
  }
}

export async function requestLogout(): Promise<void> {
  await send(() => api.post(`${API_PREFIX}/auth/logout`));
}

export async function updateProfile(profile: Profile): Promise<User> {
  return send(() => api.patch<User>(`${API_PREFIX}/auth/me`, profile), {});
}

export async function changePassword(change: PasswordChange): Promise<void> {
  await send(() => api.post(`${API_PREFIX}/auth/change-password`, change), {});
}
```

### `frontend/context/auth-context.tsx` (replaces the Phase 3 guide version)

```tsx
"use client";

import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { SESSION_EXPIRED_EVENT } from "@/lib/api";
import { clearToken, setToken } from "@/lib/auth-token";
import {
  requestLogout,
  requestToken,
  restoreSession,
  type Credentials,
  type User,
} from "@/services/auth";

type AuthState = {
  user: User | null;
  /** True until we know whether the refresh cookie still works. */
  loading: boolean;
  login: (credentials: Credentials) => Promise<User>;
  logout: () => void;
  setUser: (user: User) => void;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function restore() {
      const found = await restoreSession();
      if (!active) return;
      setUser(found);
      setLoading(false);
    }
    void restore();

    const signOut = () => setUser(null);
    window.addEventListener(SESSION_EXPIRED_EVENT, signOut);
    return () => {
      active = false;
      window.removeEventListener(SESSION_EXPIRED_EVENT, signOut);
    };
  }, []);

  const value = useMemo<AuthState>(
    () => ({
      user,
      loading,
      setUser,
      login: async (credentials) => {
        const result = await requestToken(credentials);
        setToken(result.access_token);
        setUser(result.user);
        return result.user;
      },
      logout: () => {
        clearToken();
        setUser(null);
        requestLogout().catch(() => {
          // Offline: the cookie stays until it expires, but this tab is signed out.
        });
      },
    }),
    [user, loading],
  );

  return <AuthContext value={value}>{children}</AuthContext>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider.");
  return context;
}
```

### `frontend/tests/auth-session.test.ts` (replaces the Phase 3 guide version)

```ts
// @vitest-environment jsdom
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api, SESSION_EXPIRED_EVENT } from "@/lib/api";
import { clearToken, getToken, setToken } from "@/lib/auth-token";
import { safeNextPath } from "@/lib/next-path";
import { toAuthError } from "@/services/auth";

const failure = (data: unknown) =>
  new AxiosError("failed", undefined, undefined, undefined, { data } as AxiosResponse);

const reply = (config: InternalAxiosRequestConfig, status: number, data: unknown) => {
  const response = { config, status, data, headers: {}, statusText: "" };
  return status < 400
    ? Promise.resolve(response)
    : Promise.reject(new AxiosError("failed", undefined, config, undefined, response));
};
const unauthorized = { error: { code: "unauthorized", message: "Sign in." } };

describe("expired access token", () => {
  beforeEach(clearToken);

  it("refreshes once and repeats the requests", async () => {
    let refreshes = 0;
    api.defaults.adapter = (config) => {
      if (config.url?.endsWith("/refresh")) {
        refreshes += 1;
        return reply(config, 200, { access_token: "new", user: {} });
      }
      const fresh = config.headers.get("Authorization") === "Bearer new";
      return reply(config, fresh ? 200 : 401, fresh ? "ok" : unauthorized);
    };
    setToken("old");

    const answers = await Promise.all([api.get("/a"), api.get("/b")]);

    expect(answers.map((answer) => answer.data)).toEqual(["ok", "ok"]);
    expect(refreshes).toBe(1);
  });

  it("signs out when the refresh fails", async () => {
    api.defaults.adapter = (config) => reply(config, 401, unauthorized);
    const expired = vi.fn();
    window.addEventListener(SESSION_EXPIRED_EVENT, expired);
    setToken("old");

    await expect(api.get("/a")).rejects.toThrow();

    expect(expired).toHaveBeenCalledOnce();
    expect(getToken()).toBeNull();
    window.removeEventListener(SESSION_EXPIRED_EVENT, expired);
  });
});

describe("safeNextPath", () => {
  it("keeps a path on this site", () => {
    expect(safeNextPath("/admin")).toBe("/admin");
  });

  it.each([null, "https://evil.example", "//evil.example", "/\\evil.example"])(
    "rejects %j",
    (next) => {
      expect(safeNextPath(next)).toBe("/profile");
    },
  );
});

describe("toAuthError", () => {
  it("maps server fields to form fields", () => {
    const error = toAuthError(
      failure({
        error: {
          code: "validation_error",
          message: "The request is invalid.",
          details: [{ field: "full_name", message: "Too short." }],
        },
      }),
    );
    expect(error.fieldErrors).toEqual({ name: "Too short." });
  });

  it("marks a used email", () => {
    const error = toAuthError(
      failure({ error: { code: "email_already_registered", message: "Already registered." } }),
    );
    expect(error.fieldErrors.email).toBe("Already in use.");
  });

  it("explains when the server is unreachable", () => {
    expect(toAuthError(new Error("offline")).message).toContain("could not be reached");
  });
});
```

Run this in the `frontend` folder, after you have typed all the Phase 3 files:

```powershell
npm run check
```

Expect `42 passed`.

## Step 7. Try it

1. Sign in, then reload the page. You stay signed in.
2. To see a silent refresh, add `ACCESS_TOKEN_MINUTES=1` to `backend\.env` and restart the backend.
   Sign in, wait a minute and save your profile. The backend log shows `401`, then `refresh 200`,
   then `200`. Remove the line afterwards.
3. Sign out, then open `/profile`. It sends you to the sign in page.

## Limits

- An access token keeps working until it expires, even after sign out. That is why it is short.
- Old rows stay in `refresh_tokens`. Delete expired ones from time to time.
- There is still no login rate limit.
