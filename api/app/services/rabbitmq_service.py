import aio_pika
from api.app.config import settings
from api.app.logging import get_logger
from shared import ConversionTask

logger = get_logger(__name__)


class RabbitMQService:
    def __init__(self):
        self.connection: aio_pika.Connection | None = None
        self.channel: aio_pika.Channel | None = None
        self.queue: aio_pika.Queue | None = None
        self.queue_name = "conversion_tasks"

    async def connect(self):
        self.connection = await aio_pika.connect_robust(settings.rabbitmq_url)
        self.channel = await self.connection.channel()
        logger.info("rabbitmq_connected", queue=self.queue_name)

    async def disconnect(self):
        if self.channel:
            await self.channel.close()
        if self.connection:
            await self.connection.close()
        logger.info("rabbitmq_disconnected")

    async def publish_task(self, task: ConversionTask):
        if not self.channel:
            logger.error("rabbitmq_not_connected")
            return

        message = aio_pika.Message(
            body=task.model_dump_json().encode(), delivery_mode=aio_pika.DeliveryMode.PERSISTENT
        )

        await self.channel.default_exchange.publish(
            message, routing_key=self.queue_name
        )

        logger.info("task_published", file_id=str(task.file_id))


rabbitmq_service = RabbitMQService()

