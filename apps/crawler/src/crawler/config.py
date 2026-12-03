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


@lru_cache
def get_crawler_settings() -> CrawlerSettings:
    return CrawlerSettings()
