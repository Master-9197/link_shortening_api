import logging
from uuid import uuid4

from fastapi import HTTPException
from redis import RedisError
from sqids import Sqids
from sqlalchemy import select

from app.db.config import settings
from app.db.database import new_session, redis_client
from app.models.tables import Links

logger = logging.getLogger(__name__)
sqids = Sqids(min_length=7)


class LinkShorteningService:
    @classmethod
    async def short_link(cls, url: str, user_id: int) -> str:
        async with new_session() as session:
            new_link = Links(uid=int(user_id), url=url, hash=uuid4().hex)
            session.add(new_link)

            await session.flush()  # База присваивает new_link.id

            hash_id = sqids.encode([new_link.id])
            new_link.hash = hash_id

            await session.commit()

        try:
            key = f"link:{hash_id}:url"
            await redis_client.setex(key, 48 * 3600, url)
        except RedisError:
            logger.exception(f"Failed to cache link {hash_id}")

        return f"{settings.PUBLIC_BASE_URL}/{hash_id}"

    @classmethod
    async def get_link_from_hash(cls, hash: str):
        key = f"link:{hash}:url"
        try:
            cache = await redis_client.get(key)
        except RedisError:
            logger.exception(f"Failed to read link {hash} from cache")
            cache = None

        # cache miss
        if not cache:
            async with new_session() as session:
                result = await session.execute(select(Links.url).filter_by(hash=hash))
                url = result.scalar()
                if url:
                    try:
                        await redis_client.setex(key, 48 * 3600, url)
                    except RedisError:
                        logger.exception(f"Failed to cache link {hash}")
                    return url
                else:
                    raise HTTPException(
                        status_code=404, detail="This short url not found"
                    )
        # cache hit or after fetching from database
        return cache
