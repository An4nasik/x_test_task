import json
from datetime import datetime

from redis.asyncio import Redis

from api.app.config import settings
from api.app.logging import get_logger

logger = get_logger(__name__)


class CacheService:
    def __init__(self):
        self.redis: Redis | None = None
        self.ttl = settings.cache_ttl_seconds

    async def connect(self):
        self.redis = Redis.from_url(
            settings.redis_url, encoding="utf-8", decode_responses=True
        )
        logger.info("cache_connected", redis_url=settings.redis_url)

    async def disconnect(self):
        if self.redis:
            await self.redis.close()
            logger.info("cache_disconnected")

    async def get_cached_pdf(self, file_hash: str) -> str | None:
        if not self.redis:
            return None

        key = f"file_hash:{file_hash}"
        try:
            value = await self.redis.get(key)
            if value:
                logger.info("cache_hit", file_hash=file_hash)
                data = json.loads(value)
                return data.get("pdf_path")
            logger.info("cache_miss", file_hash=file_hash)
            return None
        except Exception as e:
            logger.error("cache_get_error", error=str(e), file_hash=file_hash)
            return None

    async def cache_pdf(self, file_hash: str, pdf_path: str):
        if not self.redis:
            return

        key = f"file_hash:{file_hash}"
        value = json.dumps({"pdf_path": pdf_path, "created_at": str(datetime.utcnow())})

        try:
            await self.redis.setex(key, self.ttl, value)
            logger.info("cache_set", file_hash=file_hash, pdf_path=pdf_path)
        except Exception as e:
            logger.error("cache_set_error", error=str(e), file_hash=file_hash)

    async def invalidate_cache(self, file_hash: str) -> bool:
        if not self.redis:
            return False

        key = f"file_hash:{file_hash}"
        try:
            await self.redis.delete(key)
            logger.info("cache_invalidated", file_hash=file_hash)
            return True
        except Exception as e:
            logger.error("cache_invalidate_error", error=str(e), file_hash=file_hash)
            return False


cache_service = CacheService()

