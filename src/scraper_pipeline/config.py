from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["dev", "test", "prod"] = Field(default="dev")
    target_base_url: str = Field(default="https://books.toscrape.com/")
    max_pages: int = Field(default=3, ge=1, le=100)
    request_timeout_seconds: float = Field(default=10.0, gt=0)
    max_retries: int = Field(default=3, ge=0, le=10)
    retry_backoff_seconds: float = Field(default=1.0, ge=0.1)
    request_delay_seconds: float = Field(default=0.5, ge=0.0)
    user_agent: str = Field(default="ScraperPipelineBot/0.1 (+https://example.com/bot)")

    database_url: str = Field(
        default="postgresql+psycopg2://postgres:postgres@localhost:5432/scraper_db"
    )

    log_level: str = Field(default="INFO")
    log_file: str = Field(default="logs/pipeline.log")
    schedule_interval_minutes: int = Field(default=60, ge=1)

    @field_validator("target_base_url")
    @classmethod
    def validate_and_normalize_url(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("TARGET_BASE_URL must not be empty")

        try:
            parsed = urlsplit(cleaned)
        except ValueError as exc:
            raise ValueError(f"TARGET_BASE_URL is malformed: {exc}") from exc

        if parsed.scheme not in {"http", "https"}:
            raise ValueError("TARGET_BASE_URL must use http or https scheme")

        if not parsed.hostname:
            raise ValueError("TARGET_BASE_URL must include a valid hostname")

        _ = parsed.port

        return cleaned if cleaned.endswith("/") else f"{cleaned}/"

    @field_validator("log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = value.strip().upper()
        if upper not in allowed:
            raise ValueError(f"LOG_LEVEL must be one of {sorted(allowed)}")
        return upper


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()