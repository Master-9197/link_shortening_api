import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.authorization import router
from app.schemas.user import UserBase, UserCreate
from app.services.auth import AuthService, config


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app, base_url="https://testserver")


def test_register_accepts_json_body(client, monkeypatch):
    create_user = AsyncMock(return_value=7)
    monkeypatch.setattr(AuthService, "add_user", create_user)
    payload = {"login": "demo", "password": "test-password", "username": "Demo"}

    response = client.post("/api/register", json=payload)

    assert response.status_code == 201
    assert response.json() == {"user_id": 7}
    create_user.assert_awaited_once_with(UserCreate(**payload))


def test_login_accepts_json_body_and_sets_cookie(client, monkeypatch):
    verify_user = AsyncMock(return_value="test-token")
    monkeypatch.setattr(AuthService, "verify_user", verify_user)
    payload = {"login": "demo", "password": "test-password"}

    response = client.post("/api/login", json=payload)

    assert response.status_code == 200
    assert response.json() == {"message": "Login successful"}
    assert response.cookies[config.JWT_ACCESS_COOKIE_NAME] == "test-token"
    verify_user.assert_awaited_once_with(UserBase(**payload))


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
        ("POST", "/api/register", 422),
        ("POST", "/api/login", 422),
        ("GET", "/api/login", 405),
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
