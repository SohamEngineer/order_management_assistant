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
