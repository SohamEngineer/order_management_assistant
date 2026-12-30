"""Database queries for the shopping cart."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models import Cart, CartItem, MenuItem


class CartRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_user(self, user_id: int) -> Cart | None:
        query = (
            select(Cart)
            # Only this customer's cart. The id comes from the login token.
            .where(Cart.user_id == user_id)
            # Load the lines, their menu items and the categories now.
            # Async SQLAlchemy cannot load them later, when we read them.
            .options(
                selectinload(Cart.items)
                .joinedload(CartItem.menu_item)
                .joinedload(MenuItem.category)
            )
        )
        cart: Cart | None = await self.session.scalar(query)
        return cart