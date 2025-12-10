import asyncio
from faststream import FastStream
from worker.app.config import settings
from worker.app.logging import setup_logging, get_logger
from worker.app.consumer import broker
from worker.app.cache import cache_service

setup_logging(settings.log_level, settings.log_format)
logger = get_logger(__name__)

app = FastStream(broker)


@app.on_startup
async def startup():
    logger.info("worker_starting")
    await cache_service.connect()
    logger.info("worker_listening_for_messages")


@app.on_shutdown
async def shutdown():
    await cache_service.disconnect()
    logger.info("worker_stopped")


async def main():
    """Запуск FastStream приложения"""
    await app.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("worker_interrupted")
    except Exception as e:
        logger.error("worker_fatal_error", error=str(e), exc_info=True)
        raise

