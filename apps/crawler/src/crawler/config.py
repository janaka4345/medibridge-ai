from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class CrawlerSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env.local", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["local", "test", "dev", "staging", "production"] = "local"
    redis_url: str = "redis://localhost:6379/0"
    crawler_database_url: str = (
        "postgresql+psycopg://crawler_writer:crawler_password@localhost:5432/medibridge"
    )
    api_base_url: str = "http://localhost:8000"
    internal_api_token: str = "local-dev-insecure-internal-api-token-change-me"
    reconcile_timeout_seconds: float = 30.0

    @property
    def psycopg_database_url(self) -> str:
        url = self.crawler_database_url
        if url.startswith("postgresql+psycopg://"):
            return url.replace("postgresql+psycopg://", "postgresql://", 1)
        return url


@lru_cache
def get_crawler_settings() -> CrawlerSettings:
    return CrawlerSettings()
