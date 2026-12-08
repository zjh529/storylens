from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_ignore_empty=True,
        extra="ignore",
    )

    app_name: str = "StoryLens API"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    log_level: str = "INFO"
    api_prefix: str = "/api"
    database_url: str = "postgresql+asyncpg://storylens:storylens@localhost:5432/storylens"
    database_echo: bool = False
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )
    upload_dir: Path = Path("data/uploads")
    max_upload_bytes: int = Field(default=25 * 1024 * 1024, gt=0)

    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = ""
    llm_timeout_seconds: float = Field(default=60.0, gt=0, le=300)
    llm_max_output_tokens: int = Field(default=8_192, ge=256, le=65_536)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    llm_retry_base_delay: float = Field(default=0.5, ge=0, le=10)
    llm_structured_output_mode: Literal["json_schema", "json_object"] = "json_schema"
    llm_reasoning_effort: Literal["none", "minimal", "low", "medium", "high"] | None = None
    llm_thinking_type: Literal["enabled", "disabled"] | None = None
    # In-process cap. Book jobs are not coordinated across processes; run one worker.
    max_concurrent_books: int = Field(default=2, ge=1, le=32)
    # Optional role groups that must not merge. Groups are separated by ';',
    # names inside a group by '|'. Empty means generic main-narrative behavior.
    narrative_separated_roles: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
