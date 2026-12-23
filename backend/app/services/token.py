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
