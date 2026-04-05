"""12-factor configuration via pydantic-settings.

Reads from environment variables and an optional .env file. Never commit
real values to git — use .env.example as the documented contract.
"""

from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    bot_token: str = Field(..., min_length=10)
    database_url: str = Field(..., pattern=r"^postgresql(\+psycopg2)?://")
    webhook_base_url: str = ""
    webhook_path: str = "/webhook"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    log_level: str = "INFO"
    admin_ids: str = ""

    @field_validator("admin_ids", mode="before")
    @classmethod
    def _strip(cls, v: Any) -> str:
        return str(v or "").strip()

    @property
    def admin_id_set(self) -> set[int]:
        out: set[int] = set()
        for chunk in self.admin_ids.split(","):
            chunk = chunk.strip()
            if chunk.isdigit():
                out.add(int(chunk))
        return out

    @property
    def use_webhook(self) -> bool:
        return bool(self.webhook_base_url.strip())


settings = Settings()  # type: ignore[call-arg]
