from api.app.models.session import Base
from api.app.models.file import File
from api.app.database import engine
from api.app.logging import get_logger

logger = get_logger(__name__)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("database_tables_created")

