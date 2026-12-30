"""Shopping cart rules."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import Cart, MenuItem
from app.repositories.cart import CartRepository
from app.schemas.cart import CartItemOut, CartMenuItemOut, CartOut
from app.services.pricing import calculate_totals, line_total


def can_be_ordered(item: MenuItem) -> bool:
    # A hidden category also makes all its items unavailable.
    return item.is_active and item.is_available and item.category.is_active


class CartService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self.carts = CartRepository(session)

    async def get_cart(self, user_id: int) -> CartOut:
        cart = await self.carts.get_by_user(user_id)
        return self._to_response(cart)

    def _to_response(self, cart: Cart | None) -> CartOut:
        """Build the full cart answer. The other cart APIs will use this too."""
        # No cart yet is normal for a new customer, so it is an empty cart, not an error.
        lines = sorted(cart.items, key=lambda line: line.id) if cart else []

        items: list[CartItemOut] = []
        warnings: list[str] = []
        payable = []  # only available items count in the total

        for line in lines:
            menu_item = line.menu_item
            # The price is read from the menu every time. It is never stored in the cart.
            total = line_total(menu_item.price, line.quantity)
            available = can_be_ordered(menu_item)

            if available:
                payable.append(total)
            else:
                warnings.append(f"{menu_item.name} is unavailable. Remove it to continue.")

            items.append(
                CartItemOut(
                    id=line.id,
                    menu_item=CartMenuItemOut.model_validate(menu_item),
                    quantity=line.quantity,
                    line_total=total,
                    is_available=available,
                )
            )

        totals = calculate_totals(payable, self.settings.tax_rate)
        return CartOut(
            id=cart.id if cart else None,
            items=items,
            item_count=sum(line.quantity for line in lines),
            subtotal_amount=totals.subtotal,
            tax_rate=self.settings.tax_rate,
            tax_amount=totals.tax,
            total_amount=totals.total,
            currency=self.settings.currency,
            warnings=warnings,
            # Checkout needs at least one item, and every item must be available.
            can_checkout=bool(items) and not warnings,
        )