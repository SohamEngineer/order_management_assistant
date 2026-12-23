"""Refresh tokens: cookie, rotation, reuse detection, sign out and password change."""

from typing import Any

from fastapi.testclient import TestClient

from tests.test_auth import ACCOUNT, LOGIN, code, sign_in

REFRESH = "/api/v1/auth/refresh"
COOKIE = "refresh_token"


def cookie(client: TestClient) -> str:
    value = client.cookies.get(COOKIE)
    assert value is not None
    return value


def use_cookie(client: TestClient, value: str) -> None:
    client.cookies.clear()
    client.cookies.set(COOKIE, value)


def login(client: TestClient, **extra: Any) -> Any:
    client.post("/api/v1/auth/register", json=ACCOUNT)
    return client.post("/api/v1/auth/login", json={**LOGIN, **extra})


def test_login_sets_a_protected_cookie(client: TestClient) -> None:
    response = login(client, remember=True)

    header = response.headers["set-cookie"].lower()
    assert "httponly" in header
    assert "samesite=lax" in header
    assert "path=/api/v1/auth" in header
    assert "max-age" in header
    assert cookie(client) not in response.text
    assert response.json()["expires_in"] == 900


def test_without_remember_the_cookie_ends_with_the_browser(client: TestClient) -> None:
    assert "max-age" not in login(client).headers["set-cookie"].lower()


def test_refresh_gives_a_new_access_token_and_cookie(client: TestClient) -> None:
    login(client)
    first = cookie(client)

    response = client.post(REFRESH)

    assert response.status_code == 200
    assert cookie(client) != first
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200


def test_reusing_an_old_refresh_token_ends_the_session(client: TestClient) -> None:
    login(client)
    stolen = cookie(client)
    client.post(REFRESH)
    newest = cookie(client)

    use_cookie(client, stolen)
    assert client.post(REFRESH).status_code == 401

    use_cookie(client, newest)
    assert client.post(REFRESH).status_code == 401


def test_refresh_needs_a_valid_cookie(client: TestClient) -> None:
    assert code(client.post(REFRESH)) == "unauthorized"
    use_cookie(client, "made-up")
    assert code(client.post(REFRESH)) == "unauthorized"


def test_refresh_refuses_other_websites(client: TestClient) -> None:
    login(client)

    response = client.post(REFRESH, headers={"Origin": "http://evil.example"})

    assert response.status_code == 403


def test_logout_revokes_the_refresh_token(client: TestClient) -> None:
    login(client)
    old = cookie(client)

    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.cookies.get(COOKIE) is None

    use_cookie(client, old)
    assert client.post(REFRESH).status_code == 401


def test_password_change_signs_out_other_browsers_only(client: TestClient) -> None:
    headers = sign_in(client)
    other_browser = cookie(client)
    client.post("/api/v1/auth/login", json=LOGIN)
    this_browser = cookie(client)

    body = {"current_password": ACCOUNT["password"], "new_password": "a-brand-new-password"}
    client.post("/api/v1/auth/change-password", headers=headers, json=body)

    use_cookie(client, other_browser)
    assert client.post(REFRESH).status_code == 401
    use_cookie(client, this_browser)
    assert client.post(REFRESH).status_code == 200
