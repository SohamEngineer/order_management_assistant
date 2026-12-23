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
