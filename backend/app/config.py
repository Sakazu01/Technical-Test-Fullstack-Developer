from functools import lru_cache
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    database_url: str = (
        "postgresql+psycopg://task_app:task_app@127.0.0.1:5432/task_management"
    )
    jwt_secret: SecretStr = Field(min_length=32)
    access_token_minutes: int = Field(default=60, gt=0)
    frontend_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    task_timezone: str = "Asia/Jakarta"
    demo_password: SecretStr = Field(default=SecretStr("TaskDemo123!"), min_length=8)
    llm_model: str = ""
    llm_api_key: SecretStr = SecretStr("")
    llm_base_url: str = ""
    llm_timeout_seconds: int = Field(default=45, ge=5, le=120)
    llm_reasoning_effort: Literal["none", "minimal", "low", "medium", "high"] | None = (
        None
    )

    @field_validator("task_timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except KeyError as exc:
            raise ValueError("Use a valid IANA time zone.") from exc
        return value

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.frontend_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
