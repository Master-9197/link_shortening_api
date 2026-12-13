import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from redis.exceptions import ConnectionError as RedisConnectionError

from app.core.config import settings
from app.services.link_shortening import LinkShorteningService, sqids


class FakeSession:
    def __init__(self, generated_id=42, result_url=None):
        self.generated_id = generated_id
        self.result_url = result_url
        self.link = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return None

    def add(self, link):
        self.link = link

    async def flush(self):
        self.link.id = self.generated_id

    async def commit(self):
        return None

    async def execute(self, statement):
        return SimpleNamespace(scalar=lambda: self.result_url)


class FakeRedis:
    def __init__(self):
        self.values = {}

    async def get(self, key):
        return self.values.get(key)

    async def setex(self, key, ttl, value):
        self.values[key] = value


def test_short_link_uses_database_id_and_caches_url():
    async def scenario():
        session = FakeSession(generated_id=123)
        redis = FakeRedis()

        with (
            patch("app.services.link_shortening.new_session", return_value=session),
            patch("app.services.link_shortening.redis_client", redis),
        ):
            short_url = await LinkShorteningService.short_link(
                "https://example.com/page", user_id=7
            )

        expected_hash = sqids.encode([123])
        assert short_url == f"{settings.PUBLIC_BASE_URL}/{expected_hash}"
        assert session.link.hash == expected_hash
        assert redis.values[f"link:{expected_hash}:url"] == "https://example.com/page"

    asyncio.run(scenario())


def test_get_link_from_cache():
    async def scenario():
        redis = AsyncMock()
        redis.get.return_value = "https://example.com/cached"

        with patch("app.services.link_shortening.redis_client", redis):
            url = await LinkShorteningService.get_link_from_hash("cached-hash")

        assert url == "https://example.com/cached"
        redis.get.assert_awaited_once_with("link:cached-hash:url")

    asyncio.run(scenario())


def test_get_link_from_database_after_cache_miss():
    async def scenario():
        session = FakeSession(result_url="https://example.com/database")
        redis = AsyncMock()
        redis.get.return_value = None

        with (
            patch("app.services.link_shortening.new_session", return_value=session),
            patch("app.services.link_shortening.redis_client", redis),
        ):
            url = await LinkShorteningService.get_link_from_hash("database-hash")

        assert url == "https://example.com/database"

    asyncio.run(scenario())


def test_get_link_raises_404_when_missing_everywhere():
    async def scenario():
        session = FakeSession(result_url=None)
        redis = AsyncMock()
        redis.get.return_value = None

        with (  # noqa: SIM117
            patch("app.services.link_shortening.new_session", return_value=session),
            patch("app.services.link_shortening.redis_client", redis),
        ):
            with pytest.raises(HTTPException) as error:
                await LinkShorteningService.get_link_from_hash("missing-hash")

        assert error.value.status_code == 404

    asyncio.run(scenario())


def test_short_link_then_get_link_returns_original_url():
    async def scenario():
        session = FakeSession(generated_id=456)
        redis = FakeRedis()

        with (
            patch("app.services.link_shortening.new_session", return_value=session),
            patch("app.services.link_shortening.redis_client", redis),
        ):
            short_url = await LinkShorteningService.short_link(
                "https://example.com/round-trip", user_id=7
            )
            link_hash = short_url.rsplit("/", 1)[-1]
            url = await LinkShorteningService.get_link_from_hash(link_hash)

        assert url == "https://example.com/round-trip"

    asyncio.run(scenario())


def test_short_link_succeeds_when_redis_is_unavailable():
    async def scenario():
        session = FakeSession(generated_id=789)
        redis = AsyncMock()
        redis.setex.side_effect = RedisConnectionError("Redis is unavailable")

        with (
            patch("app.services.link_shortening.new_session", return_value=session),
            patch("app.services.link_shortening.redis_client", redis),
        ):
            short_url = await LinkShorteningService.short_link(
                "https://example.com/no-cache", user_id=7
            )

        expected_hash = sqids.encode([789])
        assert short_url == f"{settings.PUBLIC_BASE_URL}/{expected_hash}"
        assert session.link.hash == expected_hash
        redis.setex.assert_awaited_once_with(
            f"link:{expected_hash}:url",
            48 * 3600,
            "https://example.com/no-cache",
        )

    asyncio.run(scenario())


def test_get_link_falls_back_to_database_when_redis_is_unavailable():
    async def scenario():
        session = FakeSession(result_url="https://example.com/database-fallback")
        redis = AsyncMock()
        redis.get.side_effect = RedisConnectionError("Redis is unavailable")

        with (
            patch("app.services.link_shortening.new_session", return_value=session),
            patch("app.services.link_shortening.redis_client", redis),
        ):
            url = await LinkShorteningService.get_link_from_hash("fallback-hash")

        assert url == "https://example.com/database-fallback"
        redis.get.assert_awaited_once_with("link:fallback-hash:url")

    asyncio.run(scenario())
