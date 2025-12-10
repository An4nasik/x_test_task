from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from worker.app.config import settings

engine = create_async_engine(
    settings.database_url,
    echo=False,
    future=True,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    connect_args={
        "timeout": 10,
        "command_timeout": 10,
        "server_settings": {"application_name": "file_converter_worker"}
    }
)

async_session_maker = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


async def get_db() -> AsyncSession:
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()

