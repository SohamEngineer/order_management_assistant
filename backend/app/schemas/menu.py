"""Query parameters, request and response bodies for the menu."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import Category
from app.schemas.common import StrictRequest, blank_to_none


class MenuSort(StrEnum):
    NAME_ASC = "name_asc"
    PRICE_ASC = "price_asc"
    PRICE_DESC = "price_desc"
    NEWEST = "newest"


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
    sort: MenuSort = MenuSort.NAME_ASC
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
    ingredients: str | None = None
    allergens: str | None = None
    preparation_time_minutes: int | None = None

    @model_validator(mode="after")
    def hide_unverified_dietary_info(self) -> Self:
        if not self.dietary_info_verified:
            self.is_vegetarian = None
            self.is_vegan = None
            self.is_gluten_free = None
            self.ingredients = None
            self.allergens = None
        return self


class AdminMenuItemOut(MenuItemOut):
    is_active: bool
    dietary_verified_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="after")
    def hide_unverified_dietary_info(self) -> Self:
        # Admins must see unverified details, or saving the form would erase them.
        return self


class AdminMenuFilters(BaseModel):
    """The filters of GET /admin/menu. Leaving one out shows both states."""

    model_config = ConfigDict(str_strip_whitespace=True)

    search: str | None = Field(default=None, max_length=100)
    category_id: int | None = Field(default=None, ge=1)
    is_active: bool | None = None
    is_available: bool | None = None


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None
    image_url: str | None
    display_order: int
    item_count: int = 0

    @classmethod
    def from_row(cls, category: Category, item_count: int) -> Self:
        return cls.model_validate(category).model_copy(update={"item_count": item_count})


class AdminCategoryOut(CategoryOut):
    is_active: bool


class CategoryList[T](BaseModel):
    items: list[T]


class MenuItemWrite(StrictRequest):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=2000)
    price: Decimal = Field(gt=0, le=Decimal("9999.99"), decimal_places=2)
    category_id: int = Field(ge=1)
    is_available: bool = True
    is_vegetarian: bool | None = None
    is_vegan: bool | None = None
    is_gluten_free: bool | None = None
    spice_level: int | None = Field(default=None, ge=0, le=3)
    ingredients: str | None = Field(default=None, max_length=2000)
    allergens: str | None = Field(default=None, max_length=500)
    dietary_info_verified: bool = False
    preparation_time_minutes: int | None = Field(default=None, ge=1, le=180)

    @field_validator("description", "ingredients", "allergens", mode="before")
    @classmethod
    def empty_text_means_none(cls, value: object) -> object:
        return blank_to_none(value)

    @model_validator(mode="after")
    def verified_dietary_fields_are_present(self) -> Self:
        if self.dietary_info_verified and self.is_vegetarian is None:
            raise ValueError("is_vegetarian is required when dietary_info_verified is true")
        return self


class MenuItemUpdate(MenuItemWrite):
    is_active: bool = True


class AvailabilityUpdate(StrictRequest):
    is_available: bool


class CategoryWrite(StrictRequest):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    image_url: str | None = Field(default=None, max_length=500)
    display_order: int = Field(default=0, ge=0, le=999)

    @field_validator("description", "image_url", mode="before")
    @classmethod
    def empty_text_means_none(cls, value: object) -> object:
        return blank_to_none(value)


class CategoryUpdate(CategoryWrite):
    is_active: bool = True


class CategoryStatusUpdate(StrictRequest):
    is_active: bool
