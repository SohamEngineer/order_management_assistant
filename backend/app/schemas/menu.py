"""Query parameters and response bodies for the public menu."""

from decimal import Decimal
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MenuFilters(BaseModel):
    """Everything a customer can put after the `?` in GET /menu."""

    model_config = ConfigDict(str_strip_whitespace=True)

    search: str | None = Field(default=None, max_length=100)
    category_id: int | None = Field(default=None, ge=1)
    min_price: Decimal | None = Field(default=None, ge=0)
    max_price: Decimal | None = Field(default=None, ge=0)
    # True switches a filter on. False, the default, means "do not filter".
    vegetarian: bool = False
    vegan: bool = False
    gluten_free: bool = False
    available_only: bool = False
    page: int = Field(default=1, ge=1, le=10_000)
    page_size: int = Field(default=20, ge=1, le=50)

    @model_validator(mode="after")
    def check_price_range(self) -> Self:
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("min_price must not be greater than max_price")
        return self


class CategoryRef(BaseModel):
    """Reference to a category."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class MenuItemOut(BaseModel):
    """Menu item response body."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None
    price: Decimal
    image_url: str | None
    category: CategoryRef
    is_available: bool
    spice_level: int | None
    is_vegetarian: bool | None
    is_vegan: bool | None
    is_gluten_free: bool | None
    dietary_info_verified: bool

    @model_validator(mode="after")
    def hide_unverified_dietary_info(self) -> Self:
        if not self.dietary_info_verified:
            self.is_vegetarian = None
            self.is_vegan = None
            self.is_gluten_free = None
        return self