import asyncio
import json
import pytest
from pathlib import Path
from uuid import uuid4

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from redis.asyncio import Redis
import aiohttp

from api.app.config import Settings
from api.app.models import Base
from api.app.services.jwt_service import JWTService
from api.app.services.cache_service import CacheService
from api.app.services.session_service import SessionService
from api.app.services.file_service import FileService


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def test_settings():
    return Settings(
        database_url="sqlite+aiosqlite:///:memory:",
        redis_url="redis://localhost:6379/1",
        cache_ttl_seconds=3600,
        jwt_secret_key="test-secret-key",
        jwt_algorithm="HS256",
        jwt_access_token_expire_minutes=60,
        storage_path="/tmp/test_storage",
        max_file_size_mb=10,
    )


@pytest.fixture
async def db_engine(test_settings):
    engine = create_async_engine(
        test_settings.database_url,
        echo=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest.fixture
async def db_session(db_engine):
    async_session = async_sessionmaker(
        db_engine, class_=AsyncSession, expire_on_commit=False
    )

    async with async_session() as session:
        yield session


@pytest.fixture
async def redis_client():
    redis = Redis.from_url("redis://localhost:6379/1", decode_responses=True)
    try:
        await redis.ping()
        yield redis
        await redis.flushdb()
    except Exception as e:
        pytest.skip(f"Redis not available: {e}")
    finally:
        await redis.close()


@pytest.fixture
def jwt_service(redis_client):
    return JWTService(redis=redis_client)


@pytest.fixture
def cache_service():
    service = CacheService()
    service.redis = None
    return service


@pytest.fixture
def session_service():
    return SessionService()


@pytest.fixture
def file_service(tmp_path):
    import tempfile

    storage_path = tmp_path / "storage"
    storage_path.mkdir(exist_ok=True)

    service = FileService()
    service.storage_path = storage_path
    service.originals_path = storage_path / "originals"
    service.pdfs_path = storage_path / "pdfs"
    service.originals_path.mkdir(exist_ok=True)
    service.pdfs_path.mkdir(exist_ok=True)

    return service


@pytest.fixture
async def http_client():
    async with aiohttp.ClientSession() as session:
        yield session

