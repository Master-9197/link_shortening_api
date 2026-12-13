from unittest.mock import AsyncMock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.dependecies import get_current_user
from app.api.links import router
from app.core.config import settings
from app.services.link_shortening import LinkShorteningService


def test_get_user_links_returns_link_response(monkeypatch):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: 7
    client = TestClient(app)
    links = [
        {
            "id": 1,
            "url": "https://example.com",
            "hash": "abc1234",
            "short_url": f"{settings.PUBLIC_BASE_URL}/abc1234",
        }
    ]
    get_user_links = AsyncMock(return_value=links)
    monkeypatch.setattr(LinkShorteningService, "get_user_links", get_user_links)

    response = client.get("/api/user/links")

    assert response.status_code == 200
    assert response.json() == links
    get_user_links.assert_awaited_once_with(user_id=7)
