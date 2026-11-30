# backend/app/core/config.py
import json

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    PROJECT_NAME: str = "Internship Intelligence Engine"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # Database connection string (default to local PostgreSQL with psycopg3)
    DATABASE_URL: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/internships"
    )
    TEST_DATABASE_URL: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/internships_test"
    )

    CRAWLER_USER_AGENT: str = "InternshipIntelBot/1.0 (+https://github.com/internship-intel; contact@example.com)"
    CRAWLER_REQUEST_TIMEOUT_SECONDS: float = 20.0
    CRAWLER_MAX_CONCURRENCY: int = 5
    CRAWLER_RATE_LIMIT_PER_DOMAIN: float = 2.0
    CRAWLER_MAX_RESPONSE_BYTES: int = 5 * 1024 * 1024
    CRAWLER_MAX_REDIRECTS: int = 5

    # CORS configuration for Vite frontend
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, str) and v.startswith("["):
            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return [str(item) for item in parsed]
            except json.JSONDecodeError:
                return [v]
        return v  # type: ignore[return-value]


settings = Settings()
