"""Application configuration via environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    aws_region: str = Field(default="us-east-1", alias="AWS_REGION")
    bedrock_model_id: str = Field(default="", alias="BEDROCK_MODEL_ID")
    bedrock_knowledge_base_id: str = Field(default="", alias="BEDROCK_KNOWLEDGE_BASE_ID")
    knowledge_provider: Literal["local", "bedrock"] = Field(
        default="local",
        alias="KNOWLEDGE_PROVIDER",
    )
    allowed_origins: str = Field(
        default="http://localhost:5173",
        alias="ALLOWED_ORIGINS",
    )
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    external_api_base_url: str = Field(default="", alias="EXTERNAL_API_BASE_URL")
    external_api_timeout_seconds: float = Field(
        default=10.0,
        alias="EXTERNAL_API_TIMEOUT_SECONDS",
    )

    @field_validator("knowledge_provider", mode="before")
    @classmethod
    def normalize_provider(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("bedrock_model_id", mode="before")
    @classmethod
    def strip_model_id(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def validate_required(self) -> Settings:
        if not self.bedrock_model_id:
            raise ValueError(
                "BEDROCK_MODEL_ID is required. Set it to a model or inference "
                "profile ID available in your AWS account and region. "
                "Example: aws bedrock list-foundation-models --region us-east-1"
            )
        if self.knowledge_provider == "bedrock" and not self.bedrock_knowledge_base_id:
            raise ValueError(
                "BEDROCK_KNOWLEDGE_BASE_ID is required when "
                "KNOWLEDGE_PROVIDER=bedrock"
            )
        return self

    @property
    def cors_origins(self) -> list[str]:
        origins = [o.strip() for o in self.allowed_origins.split(",") if o.strip()]
        return origins or ["http://localhost:5173"]

    def public_config(self) -> dict[str, str]:
        """Return only safe, non-sensitive configuration for clients."""
        return {
            "knowledge_provider": self.knowledge_provider,
            "model_provider": "bedrock",
        }


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


def clear_settings_cache() -> None:
    """Clear cached settings (useful in tests)."""
    get_settings.cache_clear()
