"""Response bodies for the public menu."""
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator

class CategoryRef(BaseModel):
    """Reference to a category."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str

class MenuItemOut(BaseModel):
    """Menu item response body."""
    model_config=ConfigDict(from_attributes=True)
    id:int
    name:str
    slug:str
    description:str | None
    price:Decimal
    image_url:str | None
    category:CategoryRef
    is_available:bool
    spice_level:int | None
    is_vegetarian:bool | None
    dietary_info_verified:bool

    @model_validator(mode="after")
    def hide_unverified_dietary_info(self) -> Self:
        if not self.dietary_info_verified:
            self.is_vegetarian = None
        return self
