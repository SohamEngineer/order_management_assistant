"""Small menu rules, tested without a database or a server."""

import asyncio
import re
from decimal import Decimal
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.schemas.menu import CategoryRef, MenuFilters, MenuItemOut
from app.services.image_storage import ImageStorage, detect_image
from app.services.menu_admin import slugify


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Veg Burger", "veg-burger"),
        ("  Chef's   Special!  ", "chef-s-special"),
        ("!!!", "item"),
    ],
)
def test_slugify(name: str, expected: str) -> None:
    assert slugify(name) == expected


def test_min_price_cannot_be_above_max_price() -> None:
    with pytest.raises(ValidationError, match="min_price must not be greater"):
        MenuFilters(min_price=Decimal(10), max_price=Decimal(5))


def test_unverified_dietary_info_is_hidden() -> None:
    item = MenuItemOut(
        id=1,
        name="Tomato Soup",
        slug="tomato-soup",
        description=None,
        price=Decimal("4.50"),
        image_url=None,
        category=CategoryRef(id=1, name="Starters"),
        is_available=True,
        spice_level=None,
        is_vegetarian=True,
        is_vegan=True,
        is_gluten_free=True,
        dietary_info_verified=False,
        allergens="milk",
    )

    assert item.is_vegetarian is None
    assert item.allergens is None


def test_image_type_comes_from_the_content() -> None:
    assert detect_image(b"\x89PNG\r\n\x1a\n rest of file") == ("png", "image/png")
    assert detect_image(b"<script>alert(1)</script>") is None


def test_photos_get_a_random_name() -> None:
    settings = Settings(
        environment="test",
        r2_account_id="account",
        r2_bucket="photos",
        r2_public_url="https://images.example.com/",
    )
    storage = ImageStorage(settings)
    storage.client = Mock()  # nothing is sent to Cloudflare

    first = asyncio.run(storage.save(b"photo", "png", "image/png"))
    second = asyncio.run(storage.save(b"photo", "png", "image/png"))

    assert re.fullmatch(r"https://images\.example\.com/menu/[0-9a-f]{32}\.png", first)
    assert first != second
    sent = storage.client.put_object.call_args.kwargs
    assert (sent["Bucket"], sent["ContentType"]) == ("photos", "image/png")
    assert second.endswith(sent["Key"])
