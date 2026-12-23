"""Registration, login, tokens, profile, password change and role guards."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import create_access_token
from app.db.session import Database
from app.models import User

ACCOUNT = {
    "full_name": "Jordan Lee",
    "email": "Jordan@Example.com",
    "password": "correct-horse-battery",
}
LOGIN = {"email": "jordan@example.com", "password": ACCOUNT["password"]}


def in_database[T](settings: Settings, work: Callable[[AsyncSession], Awaitable[T]]) -> T:
    async def run() -> T:
        database = Database(settings.database_url)
        try:
            async with database.session_factory() as session:
                result = await work(session)
                await session.commit()
                return result
        finally:
            await database.dispose()

    return asyncio.run(run())


def set_column(settings: Settings, **values: object) -> None:
    async def work(session: AsyncSession) -> None:
        await session.execute(update(User).values(**values))

    in_database(settings, work)


def sign_in(client: TestClient) -> dict[str, str]:
    client.post("/api/v1/auth/register", json=ACCOUNT)
    token = client.post("/api/v1/auth/login", json=LOGIN).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def code(response: object) -> str:
    return str(response.json()["error"]["code"])  # type: ignore[attr-defined]


def test_register_creates_a_customer_with_a_hashed_password(
    client: TestClient, settings: Settings
) -> None:
    response = client.post("/api/v1/auth/register", json=ACCOUNT)

    assert response.status_code == 201
    assert response.json()["email"] == "jordan@example.com"
    assert response.json()["role"] == "CUSTOMER"
    assert "password" not in response.text

    async def stored_hash(session: AsyncSession) -> str:
        return str(await session.scalar(select(User.password_hash)))

    assert in_database(settings, stored_hash).startswith("$argon2id$")


@pytest.mark.parametrize(
    "change",
    [
        {"role": "ADMIN"},
        {"password": "short"},
        {"email": "not-an-email"},
        {"full_name": " A "},
        {"phone": "call me"},
    ],
)
def test_register_rejects_invalid_input(client: TestClient, change: dict[str, str]) -> None:
    response = client.post("/api/v1/auth/register", json={**ACCOUNT, **change})

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == next(iter(change))


def test_register_rejects_a_used_email(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=ACCOUNT)

    response = client.post("/api/v1/auth/register", json=ACCOUNT)

    assert response.status_code == 409
    assert code(response) == "email_already_registered"


def test_login_returns_a_token_and_records_the_time(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=ACCOUNT)

    body = client.post("/api/v1/auth/login", json=LOGIN).json()

    assert body["token_type"] == "bearer"  # noqa: S105
    assert body["expires_in"] == 900
    assert body["user"]["last_login_at"] is not None


@pytest.mark.parametrize(
    "change", [{"password": "wrong-password"}, {"email": "nobody@example.com"}]
)
def test_login_hides_which_part_was_wrong(client: TestClient, change: dict[str, str]) -> None:
    client.post("/api/v1/auth/register", json=ACCOUNT)

    response = client.post("/api/v1/auth/login", json={**LOGIN, **change})

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Invalid email or password."


def test_inactive_users_are_blocked(client: TestClient, settings: Settings) -> None:
    headers = sign_in(client)
    set_column(settings, is_active=False)

    assert code(client.post("/api/v1/auth/login", json=LOGIN)) == "account_inactive"
    assert code(client.get("/api/v1/auth/me", headers=headers)) == "account_inactive"


@pytest.mark.parametrize("header", [None, "Bearer nonsense", "Basic abc"])
def test_me_requires_a_valid_token(client: TestClient, header: str | None) -> None:
    headers = {"Authorization": header} if header else {}

    response = client.get("/api/v1/auth/me", headers=headers)

    assert response.status_code == 401
    assert code(response) == "unauthorized"


@pytest.mark.parametrize(
    ("secret", "minutes"), [(None, -1), ("another-secret-that-is-long-enough!!", 5)]
)
def test_expired_and_forged_tokens_are_rejected(
    client: TestClient, settings: Settings, secret: str | None, minutes: int
) -> None:
    user_id = client.post("/api/v1/auth/register", json=ACCOUNT).json()["id"]
    token = create_access_token(
        user_id,
        "CUSTOMER",
        secret or settings.jwt_secret_key.get_secret_value(),
        timedelta(minutes=minutes),
    )

    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_profile_update_changes_only_the_sent_fields(client: TestClient) -> None:
    headers = sign_in(client)

    client.patch("/api/v1/auth/me", headers=headers, json={"phone": "+1 555 0100"})
    body = client.get("/api/v1/auth/me", headers=headers).json()

    assert body["phone"] == "+1 555 0100"
    assert body["full_name"] == "Jordan Lee"
    email_change = client.patch("/api/v1/auth/me", headers=headers, json={"email": "a@b.com"})
    assert email_change.status_code == 422


def test_change_password(client: TestClient) -> None:
    headers = sign_in(client)
    url = "/api/v1/auth/change-password"
    new = "a-brand-new-password"

    wrong = {"current_password": "not-it", "new_password": new}
    assert client.post(url, headers=headers, json=wrong).status_code == 409

    right = {"current_password": ACCOUNT["password"], "new_password": new}
    assert client.post(url, headers=headers, json=right).status_code == 204
    assert client.post("/api/v1/auth/login", json=LOGIN).status_code == 401
    assert client.post("/api/v1/auth/login", json={**LOGIN, "password": new}).status_code == 200


def test_admin_routes_require_the_admin_role(client: TestClient, settings: Settings) -> None:
    headers = sign_in(client)
    assert client.get("/api/v1/admin/ping").status_code == 401
    assert client.get("/api/v1/admin/ping", headers=headers).status_code == 403

    # The database decides, even though the token still says CUSTOMER.
    set_column(settings, role="ADMIN")

    assert client.get("/api/v1/admin/ping", headers=headers).status_code == 200


def test_production_requires_a_jwt_secret() -> None:
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(
            environment="production",
            database_url="mariadb://u:p@db/app",
            jwt_secret_key="too-short",  # noqa: S106
        )
