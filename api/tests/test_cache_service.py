import pytest
import json
from unittest.mock import AsyncMock, MagicMock

from api.app.services.cache_service import CacheService


class TestCacheService:
    @pytest.mark.asyncio
    async def test_cache_service_initialization(self):
        service = CacheService()
        assert service.redis is None
        assert service.ttl == 3600

    @pytest.mark.asyncio
    async def test_get_cached_pdf_not_exists(self):
        service = CacheService()
        service.redis = AsyncMock()
        service.redis.get.return_value = None

        result = await service.get_cached_pdf("test_hash")
        assert result is None
        service.redis.get.assert_called_once_with("file_hash:test_hash")

    @pytest.mark.asyncio
    async def test_get_cached_pdf_exists(self):
        service = CacheService()
        service.redis = AsyncMock()

        cached_data = json.dumps(
            {"pdf_path": "/path/to/pdf.pdf", "created_at": "2025-01-01"}
        )
        service.redis.get.return_value = cached_data

        result = await service.get_cached_pdf("test_hash")
        assert result == "/path/to/pdf.pdf"

    @pytest.mark.asyncio
    async def test_cache_pdf(self):
        service = CacheService()
        service.redis = AsyncMock()

        await service.cache_pdf("test_hash", "/path/to/pdf.pdf")

        service.redis.setex.assert_called_once()
        call_args = service.redis.setex.call_args
        assert call_args[0][0] == "file_hash:test_hash"
        assert call_args[0][1] == 3600

    @pytest.mark.asyncio
    async def test_cache_pdf_no_redis(self):
        service = CacheService()
        service.redis = None

        await service.cache_pdf("test_hash", "/path/to/pdf.pdf")

    @pytest.mark.asyncio
    async def test_invalidate_cache(self):
        service = CacheService()
        service.redis = AsyncMock()

        result = await service.invalidate_cache("test_hash")
        assert result is True
        service.redis.delete.assert_called_once_with("file_hash:test_hash")

    @pytest.mark.asyncio
    async def test_invalidate_cache_no_redis(self):
        service = CacheService()
        service.redis = None

        result = await service.invalidate_cache("test_hash")
        assert result is False

    @pytest.mark.asyncio
    async def test_get_cached_pdf_error_handling(self):
        service = CacheService()
        service.redis = AsyncMock()
        service.redis.get.side_effect = Exception("Redis error")

        result = await service.get_cached_pdf("test_hash")
        assert result is None

    @pytest.mark.asyncio
    async def test_cache_pdf_error_handling(self):
        service = CacheService()
        service.redis = AsyncMock()
        service.redis.setex.side_effect = Exception("Redis error")

        await service.cache_pdf("test_hash", "/path/to/pdf.pdf")

