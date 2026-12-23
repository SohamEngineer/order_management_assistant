# Phase 3 guide: authentication with access and refresh tokens

Type the files in the order below. Every code block is the **whole file**: "new" means create it,
"replace" means remove the old contents first. Paths start inside `order_management_assistant`.

**You will build:** register, login, logout, profile, change password, access and refresh tokens,
an admin account script, role guards, and the matching screens.

**Already started?** Files you typed from the earlier version still work as a base, but these have
changed, so type them again: `config.py`, `security.py` and, if you already did them, `main.py`,
`schemas/auth.py`, `deps.py`, `routes/auth.py`, `api.ts`, `auth-token.ts`, `services/auth.ts`,
`auth-context.tsx`, `test_auth.py` and `auth-session.test.ts`.

## How the tokens work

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
   the request. You notice nothing.
3. **Rotation:** every refresh gives a new refresh token. The old one stops working.
4. **Theft check:** if an old refresh token is used again, the whole session is revoked.
5. **Sign out** revokes the session. **Password change** signs out every other browser.

## Step 1. Prepare

Stop the running backend and frontend first. Then:

```powershell
cd D:\Project\proquro\order_management_assistant
```

If you are not already on your authentication branch, create one:

```powershell
git switch -c phase-3-authentication phase-2-database
```

```powershell
cd backend
```

Skip this if you already added the libraries:

```powershell
uv add "pwdlib[argon2]" pyjwt "pydantic[email]"
```

## Step 2. Add the signing secret

Skip the first command if `backend\.env` already has `JWT_SECRET_KEY`.

```powershell
.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Put your value after the `=` in `backend\.env`. Never commit this file.

```env
JWT_SECRET_KEY=
```

`backend\.env.example` is committed, so it gets the same lines with the value left **empty**:

```env
# Signs login tokens. Create your own with:
#   python -c "import secrets; print(secrets.token_urlsafe(48))"
JWT_SECRET_KEY=
```

## Step 3. Create the new folder

```powershell
New-Item -ItemType Directory -Force app\scripts
```

Create an empty file `app\scripts\__init__.py`, if it is not there yet.

## Step 4. Backend: settings, errors and security

### `backend/app/core/config.py` (replace)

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

### `backend/app/core/errors.py` (replace)

```python
"""One error shape for every failure: `{"error": {code, message, details, request_id}}`."""

from collections.abc import Mapping, Sequence

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from app.core.logging import request_id_ctx


class AppError(Exception):
    """Base class for expected, client-facing errors raised by services."""

    status_code = 500
    code = "internal_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class ServiceUnavailableError(AppError):
    status_code = 503
    code = "service_unavailable"


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] = []
    request_id: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


def error_response(
    status_code: int,
    code: str,
    message: str,
    details: Sequence[ErrorDetail] = (),
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorBody(
            code=code,
            message=message,
            details=list(details),
            request_id=request_id_ctx.get(),
        )
    )
    return JSONResponse(body.model_dump(), status_code=status_code, headers=headers)


async def _handle_app_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)  # noqa: S101 - narrows the type for mypy
    return error_response(exc.status_code, exc.code, exc.message)


async def _handle_validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    details = [
        ErrorDetail(
            # Drop the leading "body" / "query" / "path" segment when a field name follows it.
            field=".".join(str(part) for part in (error["loc"][1:] or error["loc"])),
            message=error["msg"],
        )
        for error in exc.errors()
    ]
    return error_response(422, "validation_error", "The request is invalid.", details)


async def _handle_http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)  # noqa: S101
    return error_response(exc.status_code, "http_error", str(exc.detail), headers=exc.headers)


def register_exception_handlers(app: FastAPI) -> None:
    # Unexpected exceptions are handled in RequestContextMiddleware.
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(HTTPException, _handle_http_error)


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"


class InvalidCredentialsError(AppError):
    status_code = 401
    code = "invalid_credentials"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"


class AccountInactiveError(AppError):
    status_code = 403
    code = "account_inactive"


class EmailAlreadyRegisteredError(AppError):
    status_code = 409
    code = "email_already_registered"
```

### `backend/app/core/security.py` (new)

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

### `backend/app/main.py` (replace)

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

## Step 5. Backend: refresh token table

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

Apply the migration:

```powershell
.venv\Scripts\python.exe -m alembic upgrade head
```

```powershell
.venv\Scripts\python.exe -m alembic check
```

The second command should end with `No new upgrade operations detected.`

## Step 6. Backend: schemas, repositories and services

### `backend/app/schemas/auth.py` (new)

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

### `backend/app/repositories/user.py` (new)

```python
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        user: User | None = await self.session.scalar(select(User).where(User.email == email))
        return user

    def add(self, user: User) -> None:
        self.session.add(user)
```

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

### `backend/app/services/auth.py` (new)

```python
"""Registration, login, profile and password rules."""

import asyncio

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import (
    AccountInactiveError,
    ConflictError,
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
)
from app.core.security import DUMMY_HASH, hash_password, verify_password
from app.db.base import utcnow
from app.models import User
from app.models.enums import UserRole
from app.repositories.user import UserRepository
from app.schemas.auth import ChangePasswordRequest, ProfileUpdate, RegisterRequest

# Hashing is slow on purpose, so it runs in a thread to keep the server responsive.


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)

    async def register(self, data: RegisterRequest, role: UserRole = UserRole.CUSTOMER) -> User:
        """The public API never passes `role`; only the admin script does."""
        if await self.users.get_by_email(data.email) is not None:
            raise EmailAlreadyRegisteredError("That email is already registered.")
        user = User(
            full_name=data.full_name,
            email=data.email,
            phone=data.phone,
            password_hash=await asyncio.to_thread(hash_password, data.password),
            role=role.value,
        )
        self.users.add(user)
        try:
            await self.session.commit()
        except IntegrityError as exc:  # someone registered the same email a moment earlier
            await self.session.rollback()
            raise EmailAlreadyRegisteredError("That email is already registered.") from exc
        return user

    async def authenticate(self, email: str, password: str) -> User:
        user = await self.users.get_by_email(email)
        stored = user.password_hash if user else DUMMY_HASH
        matches = await asyncio.to_thread(verify_password, password, stored)
        if user is None or not matches:
            raise InvalidCredentialsError("Invalid email or password.")
        if not user.is_active:
            raise AccountInactiveError("This account has been deactivated.")
        user.last_login_at = utcnow()
        await self.session.commit()
        return user

    async def update_profile(self, user: User, data: ProfileUpdate) -> User:
        if "full_name" in data.model_fields_set:
            user.full_name = data.full_name
        if "phone" in data.model_fields_set:
            user.phone = data.phone
        await self.session.commit()
        return user

    async def change_password(self, user: User, data: ChangePasswordRequest) -> None:
        matches = await asyncio.to_thread(
            verify_password, data.current_password, user.password_hash
        )
        if not matches:
            raise ConflictError("The current password is incorrect.")
        if data.new_password == data.current_password:
            raise ConflictError("The new password must differ from the current one.")
        user.password_hash = await asyncio.to_thread(hash_password, data.new_password)
        await self.session.commit()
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

## Step 7. Backend: API

| Method and URL | Who can call it |
|---|---|
| `POST /api/v1/auth/register` | Anyone |
| `POST /api/v1/auth/login` | Anyone |
| `POST /api/v1/auth/refresh` | Anyone with a valid refresh cookie |
| `POST /api/v1/auth/logout` | Anyone |
| `GET /api/v1/auth/me` | Signed-in users |
| `PATCH /api/v1/auth/me` | Signed-in users |
| `POST /api/v1/auth/change-password` | Signed-in users |
| `GET /api/v1/admin/ping` | Admins |

### `backend/app/api/deps.py` (replace)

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

### `backend/app/api/routes/auth.py` (new)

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

### `backend/app/api/routes/admin.py` (new)

```python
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
```

### `backend/app/api/router.py` (replace)

```python
"""Versioned API router. Register new feature routers here."""

from fastapi import APIRouter

from app.api.routes import admin, auth
from app.core.errors import ErrorResponse

api_router = APIRouter(prefix="/api/v1", responses={422: {"model": ErrorResponse}})
api_router.include_router(auth.router)
api_router.include_router(admin.router)
```

### `backend/app/scripts/create_admin.py` (new)

```python
"""Create the first administrator. Run with: `python -m app.scripts.create_admin`."""

import asyncio
import getpass

from pydantic import ValidationError

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import Database
from app.models.enums import UserRole
from app.schemas.auth import RegisterRequest
from app.services.auth import AuthService


async def create_admin(data: RegisterRequest) -> None:
    database = Database(get_settings().database_url)
    try:
        async with database.session_factory() as session:
            await AuthService(session).register(data, role=UserRole.ADMIN)
    finally:
        await database.dispose()


def main() -> None:
    full_name = input("Full name: ")
    email = input("Email: ")
    password = getpass.getpass("Password (8 or more characters, hidden while typing): ")
    if password != getpass.getpass("Repeat password: "):
        raise SystemExit("The passwords do not match.")
    try:
        data = RegisterRequest(full_name=full_name, email=email, password=password)
    except ValidationError as exc:
        # Print only field names and messages, never the typed values.
        problems = "; ".join(f"{e['loc'][0]}: {e['msg']}" for e in exc.errors())
        raise SystemExit(problems) from None
    try:
        asyncio.run(create_admin(data))
    except AppError as exc:
        raise SystemExit(exc.message) from None
    print("Administrator created.")


if __name__ == "__main__":
    main()
```

## Step 8. Backend: tests

### `backend/tests/test_auth.py` (new)

```python
"""Registration, login, tokens, profile, password change and role guards."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import create_access_token
from app.db.session import Database
from app.models import User

ACCOUNT = {
    "full_name": "Jordan Lee",
    "email": "Jordan@Example.com",
    "password": "correct-horse-battery",
}
LOGIN = {"email": "jordan@example.com", "password": ACCOUNT["password"]}


def in_database[T](settings: Settings, work: Callable[[AsyncSession], Awaitable[T]]) -> T:
    async def run() -> T:
        database = Database(settings.database_url)
        try:
            async with database.session_factory() as session:
                result = await work(session)
                await session.commit()
                return result
        finally:
            await database.dispose()

    return asyncio.run(run())


def set_column(settings: Settings, **values: object) -> None:
    async def work(session: AsyncSession) -> None:
        await session.execute(update(User).values(**values))

    in_database(settings, work)


def sign_in(client: TestClient) -> dict[str, str]:
    client.post("/api/v1/auth/register", json=ACCOUNT)
    token = client.post("/api/v1/auth/login", json=LOGIN).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def code(response: object) -> str:
    return str(response.json()["error"]["code"])  # type: ignore[attr-defined]


def test_register_creates_a_customer_with_a_hashed_password(
    client: TestClient, settings: Settings
) -> None:
    response = client.post("/api/v1/auth/register", json=ACCOUNT)

    assert response.status_code == 201
    assert response.json()["email"] == "jordan@example.com"
    assert response.json()["role"] == "CUSTOMER"
    assert "password" not in response.text

    async def stored_hash(session: AsyncSession) -> str:
        return str(await session.scalar(select(User.password_hash)))

    assert in_database(settings, stored_hash).startswith("$argon2id$")


@pytest.mark.parametrize(
    "change",
    [
        {"role": "ADMIN"},
        {"password": "short"},
        {"email": "not-an-email"},
        {"full_name": " A "},
        {"phone": "call me"},
    ],
)
def test_register_rejects_invalid_input(client: TestClient, change: dict[str, str]) -> None:
    response = client.post("/api/v1/auth/register", json={**ACCOUNT, **change})

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == next(iter(change))


def test_register_rejects_a_used_email(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=ACCOUNT)

    response = client.post("/api/v1/auth/register", json=ACCOUNT)

    assert response.status_code == 409
    assert code(response) == "email_already_registered"


def test_login_returns_a_token_and_records_the_time(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=ACCOUNT)

    body = client.post("/api/v1/auth/login", json=LOGIN).json()

    assert body["token_type"] == "bearer"  # noqa: S105
    assert body["expires_in"] == 900
    assert body["user"]["last_login_at"] is not None


@pytest.mark.parametrize(
    "change", [{"password": "wrong-password"}, {"email": "nobody@example.com"}]
)
def test_login_hides_which_part_was_wrong(client: TestClient, change: dict[str, str]) -> None:
    client.post("/api/v1/auth/register", json=ACCOUNT)

    response = client.post("/api/v1/auth/login", json={**LOGIN, **change})

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Invalid email or password."


def test_inactive_users_are_blocked(client: TestClient, settings: Settings) -> None:
    headers = sign_in(client)
    set_column(settings, is_active=False)

    assert code(client.post("/api/v1/auth/login", json=LOGIN)) == "account_inactive"
    assert code(client.get("/api/v1/auth/me", headers=headers)) == "account_inactive"


@pytest.mark.parametrize("header", [None, "Bearer nonsense", "Basic abc"])
def test_me_requires_a_valid_token(client: TestClient, header: str | None) -> None:
    headers = {"Authorization": header} if header else {}

    response = client.get("/api/v1/auth/me", headers=headers)

    assert response.status_code == 401
    assert code(response) == "unauthorized"


@pytest.mark.parametrize(
    ("secret", "minutes"), [(None, -1), ("another-secret-that-is-long-enough!!", 5)]
)
def test_expired_and_forged_tokens_are_rejected(
    client: TestClient, settings: Settings, secret: str | None, minutes: int
) -> None:
    user_id = client.post("/api/v1/auth/register", json=ACCOUNT).json()["id"]
    token = create_access_token(
        user_id,
        "CUSTOMER",
        secret or settings.jwt_secret_key.get_secret_value(),
        timedelta(minutes=minutes),
    )

    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_profile_update_changes_only_the_sent_fields(client: TestClient) -> None:
    headers = sign_in(client)

    client.patch("/api/v1/auth/me", headers=headers, json={"phone": "+1 555 0100"})
    body = client.get("/api/v1/auth/me", headers=headers).json()

    assert body["phone"] == "+1 555 0100"
    assert body["full_name"] == "Jordan Lee"
    email_change = client.patch("/api/v1/auth/me", headers=headers, json={"email": "a@b.com"})
    assert email_change.status_code == 422


def test_change_password(client: TestClient) -> None:
    headers = sign_in(client)
    url = "/api/v1/auth/change-password"
    new = "a-brand-new-password"

    wrong = {"current_password": "not-it", "new_password": new}
    assert client.post(url, headers=headers, json=wrong).status_code == 409

    right = {"current_password": ACCOUNT["password"], "new_password": new}
    assert client.post(url, headers=headers, json=right).status_code == 204
    assert client.post("/api/v1/auth/login", json=LOGIN).status_code == 401
    assert client.post("/api/v1/auth/login", json={**LOGIN, "password": new}).status_code == 200


def test_admin_routes_require_the_admin_role(client: TestClient, settings: Settings) -> None:
    headers = sign_in(client)
    assert client.get("/api/v1/admin/ping").status_code == 401
    assert client.get("/api/v1/admin/ping", headers=headers).status_code == 403

    # The database decides, even though the token still says CUSTOMER.
    set_column(settings, role="ADMIN")

    assert client.get("/api/v1/admin/ping", headers=headers).status_code == 200


def test_production_requires_a_jwt_secret() -> None:
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(
            environment="production",
            database_url="mariadb://u:p@db/app",
            jwt_secret_key="too-short",  # noqa: S106
        )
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

### `backend/tests/test_platform.py` (replace)

```python
"""Cross-cutting behaviour: health, errors, headers, configuration and migrations."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


def test_liveness_and_readiness(client: TestClient) -> None:
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").json() == {"status": "ok"}


def test_readiness_reports_unreachable_database(tmp_path: Path) -> None:
    url = f"sqlite+aiosqlite:///{(tmp_path / 'missing' / 'app.db').as_posix()}"
    with TestClient(create_app(Settings(environment="test", database_url=url))) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"


def test_safe_request_id_is_echoed(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "trace-123"})
    assert response.headers["x-request-id"] == "trace-123"


def test_unsafe_request_id_is_replaced(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "bad id <script>"})
    assert response.headers["x-request-id"] != "bad id <script>"
    assert len(response.headers["x-request-id"]) == 32


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    response = client.get("/nope")
    assert response.status_code == 404
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]


def test_unexpected_error_is_hidden_and_keeps_cors_headers(
    app: FastAPI, client: TestClient
) -> None:
    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret internal detail")

    response = client.get("/boom", headers={"Origin": "http://localhost:3000"})

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret" not in response.text
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_cors_rejects_unknown_origin(client: TestClient) -> None:
    response = client.get("/health/live", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in response.headers


def test_mariadb_urls_use_the_async_driver() -> None:
    for url in ("mariadb://u:p@db:3306/app", "mysql://u:p@db:3306/app"):
        settings = Settings(database_url=url)
        assert settings.database_url == "mysql+asyncmy://u:p@db:3306/app"


def test_cors_origins_accept_a_comma_separated_string(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://a.test/, http://b.test")
    assert Settings().cors_origins == ["http://a.test", "http://b.test"]


def test_production_requires_mariadb() -> None:
    with pytest.raises(ValidationError, match="MariaDB async driver"):
        Settings(environment="production", database_url="sqlite+aiosqlite:///x.db")


def test_docs_are_on_locally(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_docs_are_off_in_production() -> None:
    settings = Settings(
        environment="production",
        database_url="mariadb://u:p@db/app",
        jwt_secret_key="x" * 32,
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404


def test_models_match_migrations(alembic_config: Config) -> None:
    command.upgrade(alembic_config, "head")
    # Raises if autogenerate would produce a new migration.
    command.check(alembic_config)


def test_migrations_can_be_reverted(alembic_config: Config) -> None:
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
```

Check the backend:

```powershell
.venv\Scripts\python.exe -m pytest
```

Expect `50 passed`.

```powershell
.venv\Scripts\ruff.exe check .
```

```powershell
.venv\Scripts\python.exe -m mypy
```

## Step 9. Frontend: token, API client and session

```powershell
cd ..\frontend
```

```powershell
New-Item -ItemType Directory -Force context, app\profile, app\admin, components\account
```

### `frontend/lib/auth-token.ts` (new)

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

### `frontend/lib/api.ts` (replace)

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

### `frontend/lib/next-path.ts` (new)

```ts
/** Only allow paths on this site, so `?next=` cannot send people to another website. */
export function safeNextPath(next: string | null, fallback = "/profile") {
  if (!next?.startsWith("/") || next.startsWith("//") || next.includes("\\")) return fallback;
  return next;
}
```

### `frontend/lib/schemas.ts` (replace)

```ts
/** Form validation. The backend must validate the same rules again. */
import { z } from "zod";

export const emailSchema = z
  .string()
  .trim()
  .toLowerCase()
  .min(1, "Enter your email address.")
  .pipe(z.email("Enter a valid email address."));

export const PASSWORD_RULES = [
  { label: "8 or more characters", test: (value: string) => value.length >= 8 },
  { label: "At least one letter", test: (value: string) => /[A-Za-z]/.test(value) },
  { label: "At least one number", test: (value: string) => /\d/.test(value) },
] as const;

export const newPasswordSchema = z
  .string()
  .max(128, "Use at most 128 characters.")
  .refine(
    (value) => PASSWORD_RULES.every((rule) => rule.test(value)),
    "Meet all the password rules below.",
  );

export const loginSchema = z.object({
  email: emailSchema,
  password: z.string().min(1, "Enter your password."),
  remember: z.boolean(),
});

/** Step one of sign up. */
export const signupDetailsSchema = z.object({
  name: z.string().trim().min(2, "Enter your full name.").max(80, "Use at most 80 characters."),
  email: emailSchema,
});

export const signupSchema = signupDetailsSchema
  .extend({
    password: newPasswordSchema,
    confirmPassword: z.string().min(1, "Confirm your password."),
    acceptTerms: z.boolean().refine(Boolean, "Accept the terms to continue."),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "The passwords do not match.",
    path: ["confirmPassword"],
  });

/** 0 (empty) to 4 (strong). Guidance only: the rules above decide what is allowed. */
export function passwordScore(password: string) {
  if (!password) return 0;
  if (password.length < 8) return 1;
  const points = [
    /\d/.test(password),
    /[a-z]/.test(password) && /[A-Z]/.test(password),
    /[^A-Za-z0-9]/.test(password) || password.length >= 14,
  ].filter(Boolean).length;
  return 1 + points;
}

export const profileSchema = z.object({
  full_name: z
    .string()
    .trim()
    .min(2, "Enter your full name.")
    .max(100, "Use at most 100 characters."),
  phone: z
    .string()
    .trim()
    .max(20, "Use at most 20 characters.")
    .regex(/^(\+?[0-9 -]*[0-9][0-9 -]*)?$/, "Use digits, spaces, hyphens and an optional +."),
});

export const passwordChangeSchema = z.object({
  current_password: z.string().min(1, "Enter your current password."),
  new_password: newPasswordSchema,
});
```

### `frontend/services/auth.ts` (replace)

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

### `frontend/context/auth-context.tsx` (new)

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

### `frontend/app/layout.tsx` (replace)

```tsx
import type { Metadata } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";

import { AuthProvider } from "@/context/auth-context";
import { config } from "@/lib/config";
import { themeScript } from "@/lib/theme";

import "./globals.css";

const jakarta = Plus_Jakarta_Sans({
  variable: "--font-jakarta",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: { default: config.appName, template: `%s | ${config.appName}` },
  description: "Sign in to track and manage your orders.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // The theme script edits <html> before React loads, hence suppressHydrationWarning.
    <html
      lang="en"
      data-theme="light"
      className={`${jakarta.variable} antialiased`}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="font-sans">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
```

## Step 10. Frontend: components

### `frontend/components/require-auth.tsx` (new)

```tsx
"use client";

import type { Route } from "next";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { useAuth } from "@/context/auth-context";
import type { User } from "@/services/auth";

/**
 * Hides a page from signed-out users. This is for convenience only: the backend
 * checks every request, which is what actually protects the data.
 */
export function RequireAuth({ role, children }: { role?: User["role"]; children: ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!loading && !user) router.replace(`/login?next=${encodeURIComponent(pathname)}` as Route);
  }, [loading, user, pathname, router]);

  if (loading || !user) return <p className="text-muted">Checking your session…</p>;
  if (role && user.role !== role) {
    return <p role="alert">You do not have permission to see this page.</p>;
  }
  return children;
}
```

### `frontend/components/account-nav.tsx` (new)

```tsx
"use client";

import Link from "next/link";

import { useAuth } from "@/context/auth-context";

const primary =
  "rounded-xl bg-linear-to-r from-indigo-600 to-violet-600 px-5 py-2.5 text-sm font-bold text-white shadow-lg shadow-indigo-600/30 transition hover:shadow-xl";
const secondary =
  "rounded-xl border border-border bg-surface px-5 py-2.5 text-sm font-bold transition hover:border-accent hover:text-accent";

export function AccountNav() {
  const { user, logout } = useAuth();

  if (!user) {
    return (
      <div className="flex flex-wrap gap-3">
        <Link href="/login" className={primary}>
          Sign in
        </Link>
        <Link href="/signup" className={secondary}>
          Create account
        </Link>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-3">
      <p className="w-full text-sm text-muted">Signed in as {user.full_name}</p>
      <Link href="/profile" className={primary}>
        My profile
      </Link>
      {user.role === "ADMIN" && (
        <Link href="/admin" className={secondary}>
          Admin
        </Link>
      )}
      <button type="button" onClick={logout} className={secondary}>
        Sign out
      </button>
    </div>
  );
}
```

### `frontend/components/auth/login-form.tsx` (replace)

```tsx
"use client";

import type { Route } from "next";
import { useRouter } from "next/navigation";

import { Checkbox, InputField, PasswordField } from "@/components/ui/fields";
import { FormAlert } from "@/components/ui/form-alert";
import { MailIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";
import { useAuth } from "@/context/auth-context";
import { safeNextPath } from "@/lib/next-path";
import { loginSchema } from "@/lib/schemas";
import { useForm } from "@/lib/use-form";

export function LoginForm() {
  const { login } = useAuth();
  const router = useRouter();

  const form = useForm({
    initialValues: { email: "", password: "", remember: true },
    schema: loginSchema,
    onSubmit: async (credentials, { reset }) => {
      const user = await login(credentials);
      reset();
      const next = new URLSearchParams(window.location.search).get("next");
      const home = user.role === "ADMIN" ? "/admin" : "/profile";
      router.replace(safeNextPath(next, home) as Route);
    },
  });

  return (
    <form {...form.formProps} className="flex flex-col gap-4">
      {form.formError && <FormAlert message={form.formError} />}
      <InputField
        label="Email address"
        type="email"
        autoComplete="email"
        inputMode="email"
        autoCapitalize="none"
        icon={<MailIcon />}
        {...form.field("email")}
      />
      <PasswordField label="Password" autoComplete="current-password" {...form.field("password")} />
      <Checkbox label="Keep me signed in on this device" {...form.checkbox("remember")} />
      <SubmitButton pending={form.pending} pendingLabel="Signing in…">
        Sign in
      </SubmitButton>
    </form>
  );
}
```

### `frontend/components/auth/signup-form.tsx` (replace)

```tsx
"use client";

import { useRouter } from "next/navigation";
import { useEffect, useLayoutEffect, useRef, useState, type FormEvent } from "react";

import { Checkbox, InputField, PasswordField } from "@/components/ui/fields";
import { FormAlert } from "@/components/ui/form-alert";
import { ArrowLeftIcon, MailIcon, UserIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";
import { cn } from "@/lib/cn";
import { signupDetailsSchema, signupSchema } from "@/lib/schemas";
import { useForm } from "@/lib/use-form";
import { AuthError, signup } from "@/services/auth";

import { PasswordMeter } from "./password-meter";
import { SuccessPanel } from "./success-panel";

const STEPS = ["Your details", "Secure account"];

function Stepper({ current }: { current: number }) {
  return (
    <ol className="grid grid-cols-2 gap-3" aria-label="Sign up progress">
      {STEPS.map((label, index) => (
        <li key={label} aria-current={index === current ? "step" : undefined}>
          <span aria-hidden className="block h-1.5 overflow-hidden rounded-full bg-border">
            <span
              className={cn(
                "block h-full rounded-full bg-linear-to-r from-indigo-600 to-violet-500 transition-all duration-500",
                index <= current ? "w-full" : "w-0",
              )}
            />
          </span>
          <span
            className={cn(
              "mt-2 block text-xs font-semibold",
              index === current ? "text-foreground" : "text-muted",
            )}
          >
            {index + 1}. {label}
          </span>
        </li>
      ))}
    </ol>
  );
}

export function SignupForm() {
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [createdFor, setCreatedFor] = useState<string>();
  const formElement = useRef<HTMLFormElement>(null);
  // Focus moves only after the person changes step, never on first load.
  const focusPending = useRef(false);

  useLayoutEffect(
    () => () => {
      setStep(0);
      setCreatedFor(undefined);
    },
    [],
  );

  const form = useForm({
    initialValues: {
      name: "",
      email: "",
      password: "",
      confirmPassword: "",
      acceptTerms: false,
    },
    schema: signupSchema,
    onSubmit: async ({ name, email, password }, { reset }) => {
      try {
        await signup({ name, email, password });
      } catch (error) {
        // A complaint about step one brings it back, and it stays until Continue.
        if (error instanceof AuthError && (error.fieldErrors.name || error.fieldErrors.email)) {
          goTo(0);
        }
        throw error;
      }
      reset();
      setStep(0);
      setCreatedFor(name);
    },
  });

  useEffect(() => {
    if (!focusPending.current) return;
    focusPending.current = false;
    const fields = formElement.current;
    // A rejected field comes first, otherwise the first field of the step.
    const target =
      fields?.querySelector<HTMLElement>('[aria-invalid="true"]') ??
      fields?.querySelector<HTMLElement>(`[name="${step ? "password" : "name"}"]`);
    target?.focus();
  }, [step]);

  function goTo(next: number) {
    focusPending.current = true;
    setStep(next);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    if (step === 1) return form.formProps.onSubmit(event);
    event.preventDefault();
    if (form.check(event.currentTarget, signupDetailsSchema)) goTo(1);
  }

  if (createdFor) {
    return (
      <SuccessPanel
        title={`Nice to meet you, ${createdFor.split(" ")[0]}`}
        actionLabel="Sign in"
        onAction={() => router.push("/login")}
      >
        Your account is ready.
      </SuccessPanel>
    );
  }

  return (
    <form
      {...form.formProps}
      onSubmit={handleSubmit}
      ref={formElement}
      className="flex flex-col gap-5"
    >
      <Stepper current={step} />
      {form.formError && <FormAlert message={form.formError} />}

      <div key={step} className="flex animate-rise flex-col gap-4">
        {step === 0 ? (
          <>
            <InputField
              label="Full name"
              autoComplete="name"
              icon={<UserIcon />}
              {...form.field("name")}
            />
            <InputField
              label="Email address"
              type="email"
              autoComplete="email"
              inputMode="email"
              autoCapitalize="none"
              icon={<MailIcon />}
              {...form.field("email")}
            />
          </>
        ) : (
          <>
            {/* Tells password managers which account the new password belongs to. */}
            <input
              type="email"
              autoComplete="username"
              value={form.values.email}
              readOnly
              tabIndex={-1}
              aria-hidden
              className="sr-only"
            />
            <PasswordField
              label="Password"
              autoComplete="new-password"
              {...form.field("password")}
            />
            <PasswordMeter password={form.values.password} />
            <PasswordField
              label="Confirm password"
              autoComplete="new-password"
              {...form.field("confirmPassword")}
            />
            <Checkbox
              label="I agree to the terms of service and privacy policy"
              {...form.checkbox("acceptTerms")}
            />
          </>
        )}
      </div>

      <div className="flex gap-3">
        {step === 1 && (
          <button
            type="button"
            onClick={() => goTo(0)}
            disabled={form.pending}
            className="flex h-13 items-center gap-2 rounded-xl border border-border px-4 text-sm font-semibold transition hover:border-accent hover:text-accent disabled:opacity-50"
          >
            <ArrowLeftIcon className="size-4" />
            Back
          </button>
        )}
        <SubmitButton pending={form.pending} pendingLabel="Creating account…">
          {step === 0 ? "Continue" : "Create account"}
        </SubmitButton>
      </div>
    </form>
  );
}
```

### `frontend/components/account/profile-form.tsx` (new)

```tsx
"use client";

import { useState } from "react";

import { InputField } from "@/components/ui/fields";
import { FormAlert } from "@/components/ui/form-alert";
import { UserIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";
import { useAuth } from "@/context/auth-context";
import { profileSchema } from "@/lib/schemas";
import { useForm } from "@/lib/use-form";
import { updateProfile, type User } from "@/services/auth";

export function ProfileForm({ user }: { user: User }) {
  const { setUser } = useAuth();
  const [saved, setSaved] = useState(false);
  const form = useForm({
    initialValues: { full_name: user.full_name, phone: user.phone ?? "" },
    schema: profileSchema,
    onSubmit: async (profile) => {
      setSaved(false);
      setUser(await updateProfile(profile));
      setSaved(true);
    },
  });

  return (
    <form {...form.formProps} className="flex flex-col gap-4">
      <h2 className="text-lg font-bold">Your details</h2>
      <p className="text-sm text-muted">{user.email}</p>
      {form.formError && <FormAlert message={form.formError} />}
      <InputField
        label="Full name"
        autoComplete="name"
        icon={<UserIcon />}
        {...form.field("full_name")}
      />
      <InputField
        label="Phone (optional)"
        type="tel"
        autoComplete="tel"
        icon={<UserIcon />}
        {...form.field("phone")}
      />
      <SubmitButton pending={form.pending} pendingLabel="Saving…">
        Save details
      </SubmitButton>
      <p role="status" className="text-sm text-success">
        {saved ? "Your details were saved." : ""}
      </p>
    </form>
  );
}
```

### `frontend/components/account/password-form.tsx` (new)

```tsx
"use client";

import { useState } from "react";

import { PasswordField } from "@/components/ui/fields";
import { FormAlert } from "@/components/ui/form-alert";
import { SubmitButton } from "@/components/ui/submit-button";
import { passwordChangeSchema } from "@/lib/schemas";
import { useForm } from "@/lib/use-form";
import { changePassword } from "@/services/auth";

export function PasswordForm() {
  const [saved, setSaved] = useState(false);
  const form = useForm({
    initialValues: { current_password: "", new_password: "" },
    schema: passwordChangeSchema,
    onSubmit: async (change, { reset }) => {
      setSaved(false);
      await changePassword(change);
      reset();
      setSaved(true);
    },
  });

  return (
    <form {...form.formProps} className="flex flex-col gap-4">
      <h2 className="text-lg font-bold">Change password</h2>
      {form.formError && <FormAlert message={form.formError} />}
      <PasswordField
        label="Current password"
        autoComplete="current-password"
        {...form.field("current_password")}
      />
      <PasswordField
        label="New password"
        autoComplete="new-password"
        {...form.field("new_password")}
      />
      <SubmitButton pending={form.pending} pendingLabel="Changing…">
        Change password
      </SubmitButton>
      <p role="status" className="text-sm text-success">
        {saved ? "Your password was changed." : ""}
      </p>
    </form>
  );
}
```

### `frontend/components/account/profile-panel.tsx` (new)

```tsx
"use client";

import Link from "next/link";

import { RequireAuth } from "@/components/require-auth";
import { useAuth } from "@/context/auth-context";

import { PasswordForm } from "./password-form";
import { ProfileForm } from "./profile-form";

export function ProfilePanel() {
  const { user, logout } = useAuth();
  return (
    <>
      <div className="flex items-center justify-between">
        <Link href="/" className="text-sm font-semibold text-accent">
          Home
        </Link>
        {user && (
          <button type="button" onClick={logout} className="text-sm font-semibold text-accent">
            Sign out
          </button>
        )}
      </div>
      <h1 className="text-2xl font-extrabold tracking-tight">My profile</h1>
      <RequireAuth>
        {user && (
          <>
            <ProfileForm key={user.id} user={user} />
            <PasswordForm />
          </>
        )}
      </RequireAuth>
    </>
  );
}
```

### `frontend/components/account/admin-panel.tsx` (new)

```tsx
"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { RequireAuth } from "@/components/require-auth";
import { api, API_PREFIX } from "@/lib/api";

function AdminCheck() {
  const [message, setMessage] = useState("Checking admin access…");

  useEffect(() => {
    api
      .get(`${API_PREFIX}/admin/ping`)
      .then(() => setMessage("Admin access confirmed by the server."))
      .catch(() => setMessage("The server refused admin access."));
  }, []);

  return <p role="status">{message}</p>;
}

export function AdminPanel() {
  return (
    <>
      <Link href="/" className="text-sm font-semibold text-accent">
        Home
      </Link>
      <h1 className="text-2xl font-extrabold tracking-tight">Admin</h1>
      <RequireAuth role="ADMIN">
        <AdminCheck />
      </RequireAuth>
    </>
  );
}
```

## Step 11. Frontend: pages

### `frontend/app/page.tsx` (replace)

```tsx
import { AccountNav } from "@/components/account-nav";
import { Logo } from "@/components/auth/logo";
import { BackendStatus } from "@/components/backend-status";
import { ThemeToggle } from "@/components/theme-toggle";

export default function HomePage() {
  return (
    <main className="relative flex min-h-dvh flex-col overflow-hidden px-4 py-4 sm:px-8 sm:py-6">
      <div aria-hidden className="pointer-events-none absolute inset-0">
        <div className="absolute -top-40 -right-32 size-96 rounded-full bg-indigo-500/20 blur-3xl" />
        <div className="absolute -bottom-40 -left-32 size-96 rounded-full bg-fuchsia-500/15 blur-3xl" />
      </div>

      <header className="relative flex items-center justify-between gap-3">
        <Logo />
        <ThemeToggle />
      </header>

      <div className="relative mx-auto flex w-full max-w-xl flex-1 flex-col justify-center gap-6 py-10">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Welcome</h1>
          <p className="mt-2 text-muted">
            Browse the menu, place pickup or dine-in orders, and track them as they are prepared.
          </p>
        </div>

        <BackendStatus />

        <AccountNav />
      </div>
    </main>
  );
}
```

### `frontend/app/(auth)/layout.tsx` (replace)

```tsx
import { AuthTabs } from "@/components/auth/auth-tabs";
import { Logo } from "@/components/auth/logo";
import { Showcase } from "@/components/auth/showcase";
import { ThemeToggle } from "@/components/theme-toggle";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.1fr_1fr]">
      <Showcase />
      <main className="relative flex flex-col overflow-hidden px-4 py-4 sm:px-8 sm:py-6">
        {/* Soft colour behind the card. */}
        <div aria-hidden className="pointer-events-none absolute inset-0">
          <div className="absolute -top-40 -right-32 size-96 rounded-full bg-indigo-500/20 blur-3xl" />
          <div className="absolute -bottom-40 -left-32 size-96 rounded-full bg-fuchsia-500/15 blur-3xl" />
        </div>

        <header className="relative flex items-center justify-between gap-3">
          <Logo className="lg:invisible" />
          <ThemeToggle />
        </header>

        <div className="relative mx-auto flex w-full max-w-md flex-1 flex-col justify-center gap-5 py-8">
          <AuthTabs />
          <div className="rounded-3xl border border-border bg-surface/85 p-5 shadow-2xl shadow-indigo-950/10 backdrop-blur-xl sm:p-8 dark:shadow-black/40">
            {children}
          </div>
        </div>
      </main>
    </div>
  );
}
```

### `frontend/app/profile/page.tsx` (new)

```tsx
import type { Metadata } from "next";

import { ProfilePanel } from "@/components/account/profile-panel";

export const metadata: Metadata = { title: "My profile" };

export default function ProfilePage() {
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-md flex-col gap-8 px-4 py-8">
      <ProfilePanel />
    </main>
  );
}
```

### `frontend/app/admin/page.tsx` (new)

```tsx
import type { Metadata } from "next";

import { AdminPanel } from "@/components/account/admin-panel";

export const metadata: Metadata = { title: "Admin" };

export default function AdminPage() {
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-md flex-col gap-6 px-4 py-8">
      <AdminPanel />
    </main>
  );
}
```

## Step 12. Frontend: tests

### `frontend/tests/auth-forms.test.tsx` (replace)

```tsx
// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { LoginForm } from "@/components/auth/login-form";
import { SignupForm } from "@/components/auth/signup-form";
import * as auth from "@/services/auth";

const mocks = vi.hoisted(() => ({ login: vi.fn(), replace: vi.fn(), push: vi.fn() }));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: mocks.replace, push: mocks.push }),
}));
vi.mock("@/context/auth-context", () => ({ useAuth: () => ({ login: mocks.login }) }));
vi.mock("@/services/auth", async (importOriginal) => ({
  ...(await importOriginal<typeof auth>()),
  signup: vi.fn(),
}));

const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const click = (name: string) => fireEvent.click(screen.getByRole("button", { name }));

beforeEach(() => {
  mocks.login.mockReset().mockResolvedValue({ role: "CUSTOMER" });
  mocks.replace.mockReset();
  vi.mocked(auth.signup).mockReset().mockResolvedValue();
});
afterEach(cleanup);

describe("LoginForm", () => {
  it("shows errors and does not submit an empty form", () => {
    render(<LoginForm />);
    click("Sign in");

    expect(screen.getByText("Enter your email address.")).toBeDefined();
    expect(screen.getByText("Enter your password.")).toBeDefined();
    expect(document.activeElement).toBe(screen.getByLabelText("Email address"));
    expect(mocks.login).not.toHaveBeenCalled();
  });

  it("submits valid details once", async () => {
    render(<LoginForm />);
    type("Email address", "Asha@example.com");
    type("Password", "sample-pass-1");
    click("Sign in");

    await waitFor(() => expect(mocks.replace).toHaveBeenCalledWith("/profile"));
    expect(mocks.login).toHaveBeenCalledExactlyOnceWith({
      email: "asha@example.com",
      password: "sample-pass-1",
      remember: true,
    });
  });

  it("shows the message from a rejected sign in", async () => {
    mocks.login.mockRejectedValue(new auth.AuthError("Invalid email or password."));
    render(<LoginForm />);
    type("Email address", "asha@example.com");
    type("Password", "wrong-pass-1");
    click("Sign in");

    await waitFor(() =>
      expect(screen.getByRole("alert").textContent).toContain("Invalid email or password."),
    );
  });

  it("can reveal the password", () => {
    render(<LoginForm />);
    click("Show password");
    expect(screen.getByLabelText("Password").getAttribute("type")).toBe("text");
  });
});

describe("SignupForm", () => {
  function completeFirstStep() {
    type("Full name", "Asha Rao");
    type("Email address", "asha@example.com");
    click("Continue");
  }

  function completeSecondStep() {
    type("Password", "sample-pass-1");
    type("Confirm password", "sample-pass-1");
    fireEvent.click(screen.getByRole("checkbox"));
    click("Create account");
  }

  it("stays on step one until the details are valid", () => {
    render(<SignupForm />);
    click("Continue");

    expect(screen.getByText("Enter your full name.")).toBeDefined();
    expect(screen.queryByLabelText("Confirm password")).toBeNull();
  });

  it("keeps entered details when going back", () => {
    render(<SignupForm />);
    completeFirstStep();
    expect(document.activeElement).toBe(screen.getByLabelText("Password"));
    click("Back");

    expect((screen.getByLabelText("Full name") as HTMLInputElement).value).toBe("Asha Rao");
  });

  it("creates the account without sending the confirmation or terms fields", async () => {
    render(<SignupForm />);
    completeFirstStep();
    completeSecondStep();

    await screen.findByText("Nice to meet you, Asha");
    expect(auth.signup).toHaveBeenCalledExactlyOnceWith({
      name: "Asha Rao",
      email: "asha@example.com",
      password: "sample-pass-1",
    });
  });

  async function submitWithRejectedEmail() {
    vi.mocked(auth.signup).mockRejectedValue(
      new auth.AuthError("That email is already registered.", { email: "Already in use." }),
    );
    render(<SignupForm />);
    completeFirstStep();
    completeSecondStep();
    await screen.findByText("Already in use.");
  }

  it("stays on step one while a rejected email is being corrected", async () => {
    await submitWithRejectedEmail();

    // Typing clears the error, which must not jump back to step two.
    type("Email address", "asha.rao@example.com");

    expect(screen.getByLabelText("Email address")).toBeDefined();
    expect(screen.queryByLabelText("Confirm password")).toBeNull();
  });

  it("focuses the rejected email field", async () => {
    await submitWithRejectedEmail();

    await waitFor(() =>
      expect(document.activeElement).toBe(screen.getByLabelText("Email address")),
    );
  });
});
```

### `frontend/tests/auth-session.test.ts` (new)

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

Check the frontend:

```powershell
npm run check
```

It runs formatting, lint, types and tests. Expect `42 passed`. If only the format check fails,
run `npm run format` and then `npm run check` again.

## Step 13. Try it

Create your administrator (it asks for a name, email and password):

```powershell
cd ..\backend
```

```powershell
.venv\Scripts\python.exe -m app.scripts.create_admin
```

Start both applications:

```powershell
cd ..
```

```powershell
.\run-dev.cmd
```

Open <http://localhost:3000>. Do not use `127.0.0.1:3000`, or the browser will not send the cookie.

1. **Create account**, then sign in. You land on your profile.
2. Reload the page. You stay signed in.
3. Save a phone number and change your password.
4. Open `/admin` as a customer. It says you do not have permission.
5. Sign out, then open `/profile`. It sends you to the sign in page.
6. Sign in with the admin account. It shows "Admin access confirmed by the server."

To see a silent refresh, add `ACCESS_TOKEN_MINUTES=1` to `backend\.env` and restart the backend.
Sign in, wait a minute and save your profile. The backend log shows `401`, then `refresh` with
`200`, then `200`. Remove the line afterwards.

## Step 14. Commit

```powershell
git add -A
```

```powershell
git status
```

Make sure `backend/.env` is **not** in the list, and that `backend/.env.example` is not shown as
deleted. Then commit:

```powershell
git commit -m "Add Phase 3 authentication"
```

Then mark Phase 3 `TESTED` in the Feature Status Tracker and add the new endpoints to
`docs/api.md`.

## Decisions and limits

- **Token storage (decision D-01):** access token in memory, refresh token in an `HttpOnly` cookie.
- **No login rate limit yet.** The specification asks for one. Add it before putting the app on
  the internet; the roadmap lists rate limiting under Phase 13.
- An access token keeps working until it expires, even after sign out. That is why it is short.
- Old rows stay in `refresh_tokens`. Delete expired ones from time to time.
- **Password rules:** the screens ask for a letter and a number; the API only requires 8 to 128
  characters.
- "Keep me signed in" unchecked means the cookie is removed when the browser closes.
- The sign-up page stays at `/signup` (the specification calls it `/register`).
- The seeded customers cannot sign in. Create a new account instead.
