"""Public menu: list, search, filters, sorting, details and categories."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.seed import seed
from app.models import Category, MenuItem
from tests.test_auth import code, in_database

MENU = "/api/v1/menu"
CATEGORIES = "/api/v1/categories"


@pytest.fixture(autouse=True)
def seeded_menu(client: TestClient, settings: Settings) -> None:
    """Every test in this file starts with the six seeded menu items."""
    in_database(settings, seed)


def change_item(settings: Settings, slug: str, **values: object) -> None:
    async def work(session: AsyncSession) -> None:
        await session.execute(update(MenuItem).where(MenuItem.slug == slug).values(**values))

    in_database(settings, work)


def names(client: TestClient, query: str = "") -> list[str]:
    response = client.get(f"{MENU}{query}")
    assert response.status_code == 200, response.text
    return [item["name"] for item in response.json()["items"]]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("?search=CHICKEN", ["Chicken Wings", "Grilled Chicken"]),
        ("?search=sushi", []),
        ("?search=%25", []),  # a typed % is plain text, not "match everything"
        ("?category_id=2", ["Grilled Chicken", "Margherita Pizza"]),
        ("?min_price=9.50", ["Grilled Chicken", "Margherita Pizza"]),
        ("?max_price=4.50&sort=price_asc", ["Fresh Lime Soda", "Tomato Soup"]),
        ("?category_id=2&sort=price_desc", ["Grilled Chicken", "Margherita Pizza"]),
        ("?category_id=1&sort=newest", ["Chicken Wings", "Tomato Soup"]),
        ("?vegetarian=true", []),  # the seeded items are not verified yet
        ("?page=2&page_size=4", ["Margherita Pizza", "Tomato Soup"]),
    ],
)
def test_filters_and_sorting(client: TestClient, query: str, expected: list[str]) -> None:
    assert names(client, query) == expected


def test_page_information(client: TestClient) -> None:
    body = client.get(f"{MENU}?page=2&page_size=4").json()
    assert (body["page"], body["page_size"], body["total"], body["total_pages"]) == (2, 4, 6, 2)


@pytest.mark.parametrize("query", ["?page_size=51", "?sort=cheap", "?min_price=9&max_price=1"])
def test_wrong_filters_are_rejected(client: TestClient, query: str) -> None:
    assert client.get(f"{MENU}{query}").status_code == 422


def test_hidden_items_are_not_public(client: TestClient, settings: Settings) -> None:
    change_item(settings, "tomato-soup", is_active=False)

    assert "Tomato Soup" not in names(client)
    response = client.get(f"{MENU}/1")
    assert (response.status_code, code(response)) == (404, "menu_item_not_found")
    assert client.get(CATEGORIES).json()["items"][0]["item_count"] == 1


def test_a_hidden_category_hides_its_items(client: TestClient, settings: Settings) -> None:
    async def hide(session: AsyncSession) -> None:
        await session.execute(
            update(Category).where(Category.slug == "mains").values(is_active=False)
        )

    in_database(settings, hide)

    assert "Margherita Pizza" not in names(client)
    assert client.get(f"{MENU}/3").status_code == 404
    listed = [category["name"] for category in client.get(CATEGORIES).json()["items"]]
    assert listed == ["Starters", "Desserts", "Beverages"]


def test_unavailable_items_stay_visible(client: TestClient, settings: Settings) -> None:
    change_item(settings, "tomato-soup", is_available=False)

    assert client.get(f"{MENU}/1").json()["is_available"] is False
    assert "Tomato Soup" in names(client)
    assert "Tomato Soup" not in names(client, "?available_only=true")


def test_dietary_details_are_public_only_when_verified(
    client: TestClient, settings: Settings
) -> None:
    details = {"is_vegan": True, "allergens": "celery"}
    change_item(settings, "tomato-soup", **details)
    hidden = client.get(f"{MENU}/1").json()
    assert (hidden["is_vegetarian"], hidden["is_vegan"], hidden["allergens"]) == (None, None, None)

    change_item(settings, "tomato-soup", dietary_info_verified=True)
    shown = client.get(f"{MENU}/1").json()
    assert (shown["is_vegetarian"], shown["is_vegan"], shown["allergens"]) == (True, True, "celery")
    assert names(client, "?vegan=true") == ["Tomato Soup"]


@pytest.mark.parametrize(("item_id", "status"), [("999", 404), ("0", 422), ("soup", 422)])
def test_unknown_items(client: TestClient, item_id: str, status: int) -> None:
    assert client.get(f"{MENU}/{item_id}").status_code == status


def test_categories_are_in_menu_order_with_counts(client: TestClient) -> None:
    items = client.get(CATEGORIES).json()["items"]
    assert [(item["name"], item["item_count"]) for item in items] == [
        ("Starters", 2),
        ("Mains", 2),
        ("Desserts", 1),
        ("Beverages", 1),
    ]
