import json
from redis.asyncio import Redis
from worker.app.config import settings
from worker.app.logging import get_logger
from datetime import datetime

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


cache_service = CacheService()

