import asyncio
from uuid import UUID
from faststream.rabbit import RabbitBroker
from sqlalchemy import select, update
from worker.app.config import settings
from worker.app.converter import ImageConverter
from worker.app.database import async_session_maker
from worker.app.cache import cache_service
from worker.app.logging import get_logger
from shared import ConversionTask

logger = get_logger(__name__)

broker = RabbitBroker(settings.rabbitmq_url)
converter = ImageConverter(settings.storage_path)


async def _update_file_status(file_id: UUID, status: str, error_message: str = None) -> bool:
    """Попытка обновить статус файла с retry логикой."""
    for attempt in range(3):
        try:
            async with async_session_maker() as db:
                from api.app.models import File

                update_data = {"status": status}
                if error_message:
                    update_data["error_message"] = error_message

                await db.execute(
                    update(File)
                    .where(File.id == file_id)
                    .values(**update_data)
                )
                await db.commit()
                return True
        except Exception as e:
            logger.warning(
                "status_update_retry",
                file_id=str(file_id),
                attempt=attempt + 1,
                error=str(e)
            )
            if attempt < 2:
                await asyncio.sleep(2 ** attempt)
    return False


@broker.subscriber("conversion_tasks")
async def process_conversion_task(task_data: dict):
    task = ConversionTask(**task_data)
    logger.info("task_received", file_id=str(task.file_id))

    try:
        from api.app.models import File, FileStatus

        async with async_session_maker() as db:
            await db.execute(
                update(File)
                .where(File.id == task.file_id)
                .values(status=FileStatus.PROCESSING.value)
            )
            await db.commit()

            result = await db.execute(select(File).where(File.id == task.file_id))
            db_file = result.scalar_one_or_none()

        if db_file is None:
            logger.error("file_not_found", file_id=str(task.file_id))
            return

        pdf_path = await converter.convert_to_pdf(
            task.file_path, str(task.file_id), db_file.original_format
        )

        async with async_session_maker() as db:
            await db.execute(
                update(File)
                .where(File.id == task.file_id)
                .values(pdf_path=pdf_path, status=FileStatus.COMPLETED.value)
            )
            await db.commit()

        await cache_service.cache_pdf(task.file_hash, pdf_path)

        logger.info("task_completed", file_id=str(task.file_id))

    except Exception as e:
        logger.error("task_failed", file_id=str(task.file_id), error=str(e), exc_info=True)
        await _update_file_status(task.file_id, "failed", str(e))

