from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env.local", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MediBridge AI API"
    app_env: Literal["local", "test", "dev", "staging", "production"] = "local"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://app_user:app_password@localhost:5432/medibridge"
    redis_url: str = "redis://localhost:6379/0"

    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    auth_mode: Literal["clerk", "test"] = "clerk"
    clerk_publishable_key: str = ""
    clerk_jwks_url: str = ""
    clerk_issuer: str = ""
    clerk_authorized_parties: str = ""
    clerk_webhook_secret: str = ""

    guest_cookie_signing_key: str = "local-dev-insecure-guest-signing-key-change-me"
    guest_session_ttl_hours: int = 24
    guest_purge_interval_seconds: int = 3600
    active_consent_version: str = "2026-12-01"

    dev_allow_draft: bool = False
    feature_discovery: bool = True
    feature_manual_directory: bool = True

    app_version: str = "0.1.0"

    # OpenAI / ModelProvider settings (ADR-0005)
    openai_api_key: str = ""
    openai_base_url: str | None = None
    openai_model_intake: str = "gpt-4.1-mini"
    openai_model_navigation: str = "gpt-4.1-mini"
    openai_model_synthesis: str = "gpt-4.1-mini"
    discovery_model_profile: str = "default"

    # Discovery per-node & per-turn bounds (ADR-0005)
    discovery_intake_timeout_seconds: float = 10.0
    discovery_intake_max_tokens: int = 600
    discovery_navigation_timeout_seconds: float = 10.0
    discovery_navigation_max_tokens: int = 400
    discovery_synthesis_timeout_seconds: float = 15.0
    discovery_synthesis_max_tokens: int = 600
    discovery_turn_timeout_seconds: float = 30.0
    discovery_max_llm_calls_per_turn: int = 4
    discovery_max_clarification_turns: int = 2

    # Discovery Redis sliding-window rate limits (ADR-0005)
    discovery_guest_turns_per_hour: int = 10
    discovery_guest_turns_per_24h: int = 20
    discovery_guest_ip_requests_per_hour: int = 30
    discovery_patient_turns_per_hour: int = 30
    discovery_patient_turns_per_24h: int = 100

    # LangSmith Phase-1 agent-based tracing seam (ADR-0005)
    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_endpoint: str = "https://api.smith.langchain.com"
    langsmith_workspace_id: str = ""
    langsmith_agent_id: str = "medibridge-discovery"
    langsmith_agent_environment: Literal["local", "development", "staging", "production"] = "local"
    langsmith_tracing_sampling_rate: float = 1.0

    # Ingestion internal callback & crash-recovery settings (ADR-0004, ADR-0006)
    internal_api_token: str = "local-dev-insecure-internal-api-token-change-me"
    crawl_run_stale_timeout_seconds: int = 1800

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def clerk_authorized_party_list(self) -> list[str]:
        return [
            party.strip() for party in self.clerk_authorized_parties.split(",") if party.strip()
        ]

    @property
    def sqlalchemy_database_url(self) -> str:
        url = self.database_url
        if url.startswith("postgresql+psycopg://"):
            return url
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
