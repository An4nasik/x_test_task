from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/file_converter"
    redis_url: str = "redis://redis:6379/0"
    cache_ttl_seconds: int = 3600
    rabbitmq_url: str = "amqp://guest:guest@rabbitmq:5672/"
    storage_path: str = "/app/storage"
    worker_concurrency: int = 2
    log_level: str = "INFO"
    log_format: str = "json"


settings = Settings()

