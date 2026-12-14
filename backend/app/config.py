"""Application settings loaded from environment variables."""

import secrets
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime configuration for the FoodRescue AI API."""

    APP_NAME: str = "FoodRescue AI"
    APP_VERSION: str = "1.0.0"
    DATABASE_URL: str = "sqlite:///./foodrescue.db"
    UPLOAD_DIR: Path = PROJECT_ROOT / "backend" / "uploads"
    MAX_UPLOAD_SIZE: int = Field(default=10 * 1024 * 1024, gt=0)
    SECRET_KEY: SecretStr = Field(
        default_factory=lambda: SecretStr(secrets.token_urlsafe(32))
    )
    JWT_ALGORITHM: Literal["HS256"] = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, gt=0, le=1440)
    GEMINI_API_KEY: SecretStr | None = None
    GEMINI_MODEL: str = "gemini-2.0-flash"
    GEMINI_TIMEOUT_SECONDS: float = Field(default=30.0, gt=0, le=120)
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    CORS_ORIGINS: str = (
        "http://localhost:5500,http://127.0.0.1:5500,"
        "http://localhost:3000,http://127.0.0.1:3000,"
        "https://foodrescue-99t8sfhdb-bhavya-chennam.vercel.app,"
        "https://foodrescue-ai-five.vercel.app"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("UPLOAD_DIR", mode="before")
    @classmethod
    def resolve_upload_dir(cls, value: str | Path) -> Path:
        path = Path(value)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path.resolve()

    @field_validator("CORS_ORIGINS")
    @classmethod
    def include_deployed_frontend(cls, value: str) -> str:
        deployed_origins = (
            "https://foodrescue-99t8sfhdb-bhavya-chennam.vercel.app",
            "https://foodrescue-ai-five.vercel.app",
        )
        origins = [origin.strip() for origin in value.split(",") if origin.strip()]
        for origin in deployed_origins:
            if origin not in origins:
                origins.append(origin)
        return ",".join(origins)

    @field_validator("SECRET_KEY", mode="before")
    @classmethod
    def generate_secret_when_empty(cls, value: str | SecretStr) -> str | SecretStr:
        if value is None or value == "":
            return secrets.token_urlsafe(32)
        return value


settings = Settings()
