from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env.local", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_name: str = "Deep Agent Chat API"
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = False
    log_level: str = "INFO"

    # OpenAI / model
    openai_api_key: str
    openai_model: str = "gpt-4o-mini"

    # Database
    database_url: str

    # Auth
    auth_mode: Literal["dev", "jwt"] = "dev"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    dev_user_id: str = "00000000-0000-0000-0000-000000000001"
    dev_user_display_name: str = "Dev User"

    # CORS
    cors_origins: str = "http://localhost:3000"

    # LangSmith observability
    langsmith_tracing: bool = False
    langsmith_api_key: str | None = None
    langsmith_project: str = "deep-agent-chat"

    # Agent runtime
    agent_system_prompt: str = "You are a helpful assistant."
    enable_langgraph_checkpointer: bool = False
    tavily_api_key: str | None = None

    # Celery (research runs)
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    # MinIO (research Document bytes)
    minio_endpoint: str = "http://localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_bucket: str = "research-documents"

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip() for origin in self.cors_origins.split(",") if origin.strip()
        ]

    @property
    def async_database_url(self) -> str:
        url = self.database_url
        if url.startswith("postgresql+psycopg://"):
            return url
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
