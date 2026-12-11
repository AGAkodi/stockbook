"""Application settings, loaded from environment variables and backend/.env."""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Keys the app cannot run in production without (CLAUDE.md "Environment").
REQUIRED_IN_PROD: tuple[str, ...] = (
    "database_url",
    "supabase_url",
    "supabase_service_key",
    "anthropic_api_key",
    "wa_phone_number_id",
    "wa_access_token",
    "wa_verify_token",
    "wa_app_secret",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Core
    app_env: Literal["dev", "test", "prod"] = "dev"
    timezone: str = "Africa/Lagos"
    database_url: str = ""
    supabase_url: str = ""
    supabase_service_key: SecretStr | None = None
    supabase_bucket: str = "stockbook-media"

    # LLM
    anthropic_api_key: SecretStr | None = None
    model_smart: str = "claude-sonnet-5-5"
    model_fast: str = "claude-haiku-5-5"

    # Speech
    openai_api_key: SecretStr | None = None
    whisper_mode: Literal["api", "local"] = "api"

    # WhatsApp
    wa_phone_number_id: str = ""
    wa_access_token: SecretStr | None = None
    wa_verify_token: SecretStr | None = None
    wa_app_secret: SecretStr | None = None
    wa_graph_version: str = "v23.0"
    wa_alert_template: str = ""

    # Telegram
    telegram_bot_token: SecretStr | None = None
    channel: Literal["whatsapp", "telegram"] = "whatsapp"

    # Demo
    demo_shop_phone: str = ""

    def missing_required(self) -> list[str]:
        """Names of production-required settings that are empty."""
        missing = []
        for name in REQUIRED_IN_PROD:
            value = getattr(self, name)
            if isinstance(value, SecretStr):
                value = value.get_secret_value()
            if not value:
                missing.append(name.upper())
        return missing

    @model_validator(mode="after")
    def _require_keys_in_prod(self) -> "Settings":
        if self.app_env == "prod" and (missing := self.missing_required()):
            raise ValueError(f"Missing required settings in prod: {', '.join(missing)}")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
