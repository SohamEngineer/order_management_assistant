"""Menu management: items, categories and photos. For admins only."""

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.seed import seed
from app.models import User
from tests.test_auth import code, in_database, sign_in

ITEMS = "/api/v1/admin/menu"
CATEGORIES = "/api/v1/admin/categories"
MENU = "/api/v1/menu"
BURGER = {"name": "Veg Burger", "price": "6.50", "category_id": 2}
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100
WEBP = b"RIFF0000WEBP" + b"0" * 100


@pytest.fixture
def admin(client: TestClient, settings: Settings) -> TestClient:
    """A signed in admin and the six seeded menu items."""
    in_database(settings, seed)
    client.headers.update(sign_in(client))

    async def promote(session: AsyncSession) -> None:
        admin = update(User).where(User.email == "jordan@example.com")
        await session.execute(admin.values(role="ADMIN"))

    in_database(settings, promote)
    return client


def create(admin: TestClient, **change: Any) -> dict[str, Any]:
    response = admin.post(ITEMS, json=BURGER | change)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def test_every_route_needs_an_admin(client: TestClient, settings: Settings) -> None:
    in_database(settings, seed)
    customer = sign_in(client)
    routes = [
        ("GET", ITEMS),
        ("POST", ITEMS),
        ("GET", f"{ITEMS}/1"),
        ("PUT", f"{ITEMS}/1"),
        ("DELETE", f"{ITEMS}/1"),
        ("PATCH", f"{ITEMS}/1/availability"),
        ("POST", f"{ITEMS}/1/image"),
        ("GET", CATEGORIES),
        ("POST", CATEGORIES),
        ("PUT", f"{CATEGORIES}/1"),
        ("PATCH", f"{CATEGORIES}/1/status"),
        ("DELETE", f"{CATEGORIES}/1"),
    ]
    for method, url in routes:
        assert client.request(method, url).status_code == 401, (method, url)
        assert client.request(method, url, headers=customer).status_code == 403, (method, url)


# Menu items


def test_a_new_item_appears_on_the_menu(admin: TestClient) -> None:
    item = create(admin, description="  ")

    assert item["slug"] == "veg-burger"
    assert (item["is_active"], item["is_available"], item["description"]) == (True, True, None)
    assert item["category"] == {"id": 2, "name": "Mains"}
    assert admin.get(f"{MENU}?search=burger").json()["total"] == 1
    assert admin.get(f"{ITEMS}/{item['id']}").json() == item


@pytest.mark.parametrize(
    "change",
    [
        {"name": "X"},
        {"price": "0"},
        {"price": "8.505"},
        {"price": "10000"},
        {"spice_level": 4},
        {"preparation_time_minutes": 0},
        {"dietary_info_verified": True},  # without saying whether it is vegetarian
        {"slug": "my-own-slug"},
    ],
)
def test_invalid_items_are_rejected(admin: TestClient, change: dict[str, Any]) -> None:
    assert admin.post(ITEMS, json=BURGER | change).status_code == 422


def test_item_conflicts_and_missing_records(admin: TestClient) -> None:
    create(admin)
    results = [
        admin.post(ITEMS, json=BURGER),
        admin.post(ITEMS, json=BURGER | {"name": "Wrap", "category_id": 99}),
        admin.put(f"{ITEMS}/1", json=BURGER),
        admin.put(f"{ITEMS}/99", json=BURGER | {"name": "Wrap"}),
        admin.get(f"{ITEMS}/99"),
        admin.delete(f"{ITEMS}/99"),
    ]
    assert [(response.status_code, code(response)) for response in results] == [
        (409, "menu_item_name_exists"),
        (404, "category_not_found"),
        (409, "menu_item_name_exists"),
        (404, "menu_item_not_found"),
        (404, "menu_item_not_found"),
        (404, "menu_item_not_found"),
    ]


def test_similar_names_get_different_slugs(admin: TestClient) -> None:
    assert create(admin)["slug"] == "veg-burger"
    assert create(admin, name="Veg Burger!")["slug"] == "veg-burger-2"


def test_changing_the_price_keeps_unverified_details(admin: TestClient) -> None:
    item = create(admin, ingredients="potato, peas", allergens="wheat", is_vegetarian=True)
    # The admin sees them, but customers do not until they are verified.
    assert item["ingredients"] == "potato, peas"
    assert admin.get(f"{MENU}/{item['id']}").json()["ingredients"] is None

    form = {name: item[name] for name in ("ingredients", "allergens", "is_vegetarian")}
    response = admin.put(f"{ITEMS}/{item['id']}", json=BURGER | form | {"price": "7.25"})

    assert response.json()["price"] == "7.25"
    assert response.json()["ingredients"] == "potato, peas"
    assert response.json()["is_vegetarian"] is True


def test_verification_ends_when_the_details_change(admin: TestClient) -> None:
    verified = {"is_vegetarian": True, "allergens": "wheat", "dietary_info_verified": True}
    item = create(admin, **verified)
    url = f"{ITEMS}/{item['id']}"
    assert item["dietary_verified_at"] is not None

    # Saving something else keeps the date of the verification.
    same = admin.put(url, json=BURGER | verified | {"price": "7.00"}).json()
    assert same["dietary_verified_at"] == item["dietary_verified_at"]

    # New allergens without a new confirmation are not verified any more.
    changed = {"is_vegetarian": True, "allergens": "wheat, milk"}
    after = admin.put(url, json=BURGER | changed).json()
    assert (after["dietary_info_verified"], after["dietary_verified_at"]) == (False, None)
    assert admin.get(f"{MENU}/{item['id']}").json()["allergens"] is None

    # Confirming in the same request is allowed.
    again = admin.put(url, json=BURGER | changed | {"dietary_info_verified": True}).json()
    assert again["dietary_verified_at"] is not None


def test_moving_an_item_to_another_category(admin: TestClient) -> None:
    response = admin.put(f"{ITEMS}/1", json=BURGER | {"category_id": 3})
    assert response.json()["category"] == {"id": 3, "name": "Desserts"}


def test_a_deactivated_item_can_come_back(admin: TestClient) -> None:
    assert admin.delete(f"{ITEMS}/1").status_code == 204
    assert admin.delete(f"{ITEMS}/1").status_code == 204  # repeating it is fine
    assert admin.get(f"{MENU}/1").status_code == 404
    assert admin.get(f"{ITEMS}/1").json()["is_active"] is False

    restored = {"name": "Tomato Soup", "price": "4.50", "category_id": 1, "is_active": True}
    assert admin.put(f"{ITEMS}/1", json=restored).status_code == 200
    assert admin.get(f"{MENU}/1").status_code == 200


def test_availability_and_list_filters(admin: TestClient) -> None:
    changed = admin.patch(f"{ITEMS}/2/availability", json={"is_available": False})
    assert changed.json()["is_available"] is False
    admin.delete(f"{ITEMS}/1")

    def found(query: str) -> list[str]:
        return [item["name"] for item in admin.get(f"{ITEMS}{query}").json()]

    assert len(found("")) == 6
    assert found("?is_active=false") == ["Tomato Soup"]
    assert found("?is_available=false") == ["Chicken Wings"]
    assert found("?category_id=2&search=pizza") == ["Margherita Pizza"]


# Categories


def test_category_life(admin: TestClient) -> None:
    body = {"name": " Side Dishes ", "description": "", "display_order": 9}
    response = admin.post(CATEGORIES, json=body)
    category = response.json()
    assert response.status_code == 201
    assert (category["name"], category["slug"]) == ("Side Dishes", "side-dishes")
    assert (category["description"], category["is_active"]) == (None, True)
    url = f"{CATEGORIES}/{category['id']}"

    renamed = admin.put(url, json={"name": "Sides", "display_order": 0}).json()
    assert (renamed["slug"], renamed["display_order"]) == ("sides", 0)

    assert admin.delete(url).status_code == 204
    assert admin.delete(url).status_code == 404


def test_category_rules(admin: TestClient) -> None:
    results = [
        admin.post(CATEGORIES, json={"name": "Mains"}),
        admin.put(f"{CATEGORIES}/1", json={"name": "Mains"}),
        admin.put(f"{CATEGORIES}/99", json={"name": "Sides"}),
        admin.post(CATEGORIES, json={"name": "Sides", "display_order": 1000}),
        admin.post(CATEGORIES, json={"name": "S"}),
    ]
    assert [(response.status_code, code(response)) for response in results] == [
        (409, "category_name_exists"),
        (409, "category_name_exists"),
        (404, "category_not_found"),
        (422, "validation_error"),
        (422, "validation_error"),
    ]


def test_a_category_with_hidden_items_cannot_be_deleted(admin: TestClient) -> None:
    admin.delete(f"{ITEMS}/5")  # the only dessert is hidden now

    response = admin.delete(f"{CATEGORIES}/3")

    assert (response.status_code, code(response)) == (409, "category_in_use")
    assert "hide the category" in response.json()["error"]["message"]
    assert admin.get(CATEGORIES).json()["items"][2]["item_count"] == 1


def test_hiding_a_category_does_not_change_its_items(admin: TestClient) -> None:
    hidden = admin.patch(f"{CATEGORIES}/1/status", json={"is_active": False}).json()
    assert (hidden["is_active"], hidden["item_count"]) == (False, 2)
    assert admin.get(f"{MENU}/1").status_code == 404
    assert admin.get(f"{ITEMS}/1").json()["is_active"] is True

    listed = admin.get(CATEGORIES).json()["items"]
    assert [category["is_active"] for category in listed] == [False, True, True, True]

    admin.patch(f"{CATEGORIES}/1/status", json={"is_active": True})
    assert admin.get(f"{MENU}/1").status_code == 200


# Photos. The storage is replaced, so nothing reaches Cloudflare.


class FakeStorage:
    def __init__(self) -> None:
        self.saved: list[tuple[str, str]] = []
        self.deleted: list[str] = []

    async def save(self, data: bytes, extension: str, content_type: str) -> str:
        self.saved.append((extension, content_type))
        return f"https://images.example.com/menu/{len(self.saved)}.{extension}"

    async def delete(self, url: str) -> None:
        self.deleted.append(url)


@pytest.fixture
def storage(app: FastAPI, admin: TestClient) -> FakeStorage:
    fake = FakeStorage()
    app.state.image_storage = fake
    return fake


def upload(admin: TestClient, data: bytes, item_id: int = 1) -> Any:
    files = {"file": ("photo.png", data, "image/png")}
    return admin.post(f"{ITEMS}/{item_id}/image", files=files)


def test_a_new_photo_replaces_the_old_one(admin: TestClient, storage: FakeStorage) -> None:
    first = upload(admin, PNG)
    assert first.json() == {"id": 1, "image_url": "https://images.example.com/menu/1.png"}

    # The type comes from the content, not from the file name.
    second = upload(admin, WEBP).json()["image_url"]
    assert second == "https://images.example.com/menu/2.webp"
    assert storage.saved == [("png", "image/png"), ("webp", "image/webp")]
    assert storage.deleted == ["https://images.example.com/menu/1.png"]
    assert admin.get(f"{MENU}/1").json()["image_url"] == second


@pytest.mark.parametrize(
    ("data", "item_id", "status"),
    [
        (b"<script>alert(1)</script>", 1, 415),
        (b"", 1, 415),
        (PNG + b"0" * (2 * 1024 * 1024), 1, 413),
        (PNG, 99, 404),
    ],
)
def test_bad_photos_are_rejected(
    admin: TestClient, storage: FakeStorage, data: bytes, item_id: int, status: int
) -> None:
    assert upload(admin, data, item_id).status_code == status
    assert storage.saved == []


def test_upload_without_storage_settings(app: FastAPI, admin: TestClient) -> None:
    app.state.image_storage = None
    assert upload(admin, PNG).status_code == 503
