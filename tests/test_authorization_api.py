import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.authorization import router
from app.core.config import settings
from app.core.oauth_settings import oauth
from app.main import app
from app.schemas.user import UserBase, UserCreate
from app.services.auth import AuthService, OAuthService, config


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app, base_url="https://testserver")


def test_register_accepts_json_body(client, monkeypatch):
    create_user = AsyncMock(return_value=7)
    monkeypatch.setattr(AuthService, "add_user", create_user)
    payload = {"login": "demo", "password": "test-password", "username": "Demo"}

    response = client.post("/register", json=payload)

    assert response.status_code == 201
    assert response.json() == {"user_id": 7}
    create_user.assert_awaited_once_with(UserCreate(**payload))


def test_login_accepts_json_body_and_sets_cookie(client, monkeypatch):
    verify_user = AsyncMock(return_value="test-token")
    monkeypatch.setattr(AuthService, "verify_user", verify_user)
    payload = {"login": "demo", "password": "test-password"}

    response = client.post("/login", json=payload)

    assert response.status_code == 200
    assert response.json() == {"message": "Login successful"}
    assert response.cookies[config.JWT_ACCESS_COOKIE_NAME] == "test-token"
    verify_user.assert_awaited_once_with(UserBase(**payload))


def test_google_login_carries_session_state_to_callback(monkeypatch):
    google = oauth.google
    metadata = AsyncMock(
        return_value={"authorization_endpoint": "https://accounts.example/authorize"}
    )
    exchange_code = AsyncMock(
        return_value={"access_token": "google-access-token", "id_token": "id-token"}
    )
    user_info = {
        "sub": "google-user-id",
        "email": "demo@example.com",
        "name": "Demo",
    }
    parse_id_token = AsyncMock(return_value=user_info)
    authenticate = AsyncMock(return_value="app-access-token")
    monkeypatch.setattr(google, "load_server_metadata", metadata)
    monkeypatch.setattr(google, "fetch_access_token", exchange_code)
    monkeypatch.setattr(google, "parse_id_token", parse_id_token)
    monkeypatch.setattr(OAuthService, "authenticate", authenticate)

    client = TestClient(app, follow_redirects=False)
    redirect = client.get("/auth/google/login")

    assert redirect.status_code == 302
    assert "session" in redirect.cookies
    params = parse_qs(urlsplit(redirect.headers["location"]).query)
    assert params["redirect_uri"] == [settings.GOOGLE_REDIRECT_URI]

    callback = client.get(
        "/auth/google/callback",
        params={"code": "google-code", "state": params["state"][0]},
    )

    assert callback.status_code == 200
    assert callback.json() == {"access_token": "app-access-token"}
    exchange_code.assert_awaited_once()
    assert exchange_code.await_args.kwargs["code"] == "google-code"
    parse_id_token.assert_awaited_once()
    assert parse_id_token.await_args.kwargs["nonce"] == params["nonce"][0]
    authenticate.assert_awaited_once_with(
        provider="google",
        provider_user_id=user_info["sub"],
        email=user_info["email"],
        name=user_info["name"],
    )


def test_registration_does_not_cache_password_in_redis(monkeypatch):
    async def scenario():
        session = AsyncMock()
        session.__aenter__.return_value = session
        session.add = MagicMock(side_effect=lambda user: setattr(user, "id", 7))
        redis_client = AsyncMock()

        monkeypatch.setattr("app.services.auth.new_session", lambda: session)
        monkeypatch.setattr("app.db.database.redis_client", redis_client)
        monkeypatch.setattr("app.services.auth.pass_mngr.hash", lambda password: "hash")

        user_id = await AuthService.add_user(
            UserCreate(login="demo", password="test-password", username="Demo")
        )

        assert user_id == 7
        session.add.assert_called_once()
        session.commit.assert_awaited_once()
        assert not redis_client.mock_calls

    asyncio.run(scenario())


def test_login_reads_password_hash_from_database_without_redis(monkeypatch):
    async def scenario():
        session = AsyncMock()
        session.__aenter__.return_value = session
        session.execute.return_value = SimpleNamespace(
            first=lambda: ("stored-password-hash", 7)
        )
        redis_client = AsyncMock()
        verified_credentials = []

        monkeypatch.setattr("app.services.auth.new_session", lambda: session)
        monkeypatch.setattr("app.db.database.redis_client", redis_client)
        monkeypatch.setattr(
            "app.services.auth.pass_mngr.verify",
            lambda password, hashed_password: verified_credentials.append(
                (password, hashed_password)
            )
            or True,
        )
        monkeypatch.setattr(
            "app.services.auth.auth.create_access_token",
            lambda uid: f"token-{uid}",
        )

        token = await AuthService.verify_user(
            UserBase(login="demo", password="test-password")
        )

        assert token == "token-7"
        assert verified_credentials == [("test-password", "stored-password-hash")]
        session.execute.assert_awaited_once()
        assert not redis_client.mock_calls

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("method", "path", "expected_status"),
    [
        ("POST", "/register", 422),
        ("POST", "/login", 422),
        ("GET", "/login", 405),
    ],
)
def test_auth_rejects_query_only_credentials(
    client, monkeypatch, method, path, expected_status
):
    create_user = AsyncMock()
    verify_user = AsyncMock()
    monkeypatch.setattr(AuthService, "add_user", create_user)
    monkeypatch.setattr(AuthService, "verify_user", verify_user)

    response = client.request(
        method,
        path,
        params={"login": "demo", "password": "test-password", "username": "Demo"},
    )

    assert response.status_code == expected_status
    create_user.assert_not_awaited()
    verify_user.assert_not_awaited()
