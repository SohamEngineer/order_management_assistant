"""Response bodies for the shopping cart."""
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

class CartMenuItemOut (BaseModel):
    """A menu item in the shopping cart."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    price: Decimal
    image_url: str | None

class CartItemOut(BaseModel):
    id: int  # the id of the cart line, not of the menu item
    menu_item: CartMenuItemOut
    quantity: int
    line_total: Decimal
    is_available: bool

class CartOut(BaseModel):
    id:int | None 
    items : list[CartItemOut]
    item_count: int
    subtotal_amount: Decimal
    tax_rate : Decimal
    tax_amount: Decimal
    currency: str
    warnings: list[str]
    can_checkout: bool