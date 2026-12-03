from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "PulseFlow API"
    environment: str = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    database_url: str = Field(
        default="postgresql+asyncpg://pulseflow:pulseflow@localhost:5432/pulseflow"
    )
    redis_url: str = "redis://localhost:6379/0"
    rabbitmq_url: str = "amqp://pulseflow:pulseflow@localhost:5672/"
    secret_key: SecretStr = SecretStr("change-me-in-development")
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 30
    job_lease_seconds: int = 60
    job_max_attempts: int = 3
    retry_base_seconds: int = 30
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "no-reply@pulseflow.local"
    smtp_timeout_seconds: int = 10
    admin_email: str = "admin@pulseflow.local"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="PULSEFLOW_",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
