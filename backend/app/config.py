"""Application settings, loaded from environment variables and backend/.env."""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Keys the app cannot run in production without (CLAUDE.md "Environment").
REQUIRED_IN_PROD: tuple[str, ...] = (
    "database_url",
    "s3_endpoint",
    "s3_access_key_id",
    "s3_secret_access_key",
    "groq_api_key",
)
# Extra keys needed only by the active chat channel.
REQUIRED_BY_CHANNEL: dict[str, tuple[str, ...]] = {
    "telegram": ("telegram_bot_token",),
    "whatsapp": ("wa_phone_number_id", "wa_access_token", "wa_verify_token", "wa_app_secret"),
}


def secret_value(value: SecretStr | None) -> str:
    return value.get_secret_value() if value else ""


def _secret(value: SecretStr | None) -> str:
    return value.get_secret_value() if value else ""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Core
    app_env: Literal["dev", "test", "prod"] = "dev"
    timezone: str = "Africa/Lagos"
    database_url: SecretStr | None = None
    database_url_direct: SecretStr | None = None

    # File storage: any S3-compatible service. The demo uses Neon Object Storage.
    s3_endpoint: str = ""
    s3_region: str = "us-east-1"
    s3_access_key_id: SecretStr | None = None
    s3_secret_access_key: SecretStr | None = None
    s3_bucket: str = "stockbook-media"

    # LLM and speech: Groq (OpenAI-compatible API). Decided 2026-12-12 for cost.
    groq_api_key: SecretStr | None = None
    groq_base_url: str = "https://api.groq.com/openai/v1"
    model_smart: str = "openai/gpt-oss-120b"  # statement fallback, summaries
    model_fast: str = "openai/gpt-oss-20b"  # classification, restock parsing, chat
    model_vision: str = "qwen/qwen3.8-27b"  # shelf photos, receipts
    llm_timeout_s: float = 60.0
    whisper_model: str = "whisper-large-v3-turbo"

    # WhatsApp
    wa_phone_number_id: str = ""
    wa_access_token: SecretStr | None = None
    wa_verify_token: SecretStr | None = None
    wa_app_secret: SecretStr | None = None
    wa_graph_version: str = "v23.0"
    wa_alert_template: str = ""

    # Telegram
    telegram_bot_token: SecretStr | None = None
    channel: Literal["whatsapp", "telegram"] = "telegram"  # demo runs on Telegram

    # Owner accounts (sign-up, sign-in codes, dashboard API). Both secrets are shared with the
    # dashboard: SESSION_SECRET signs sessions, DASHBOARD_API_KEY lets only it call /api.
    session_secret: SecretStr | None = None
    dashboard_api_key: SecretStr | None = None
    telegram_bot_username: str = ""  # filled from Telegram's getMe when empty
    dashboard_url: str = ""  # public dashboard address, shown to new people so they can sign up

    # Demo
    demo_shop_phone: str = ""
    demo_staff_phone: str = ""

    @property
    def storage_configured(self) -> bool:
        return bool(
            self.s3_endpoint
            and _secret(self.s3_access_key_id)
            and _secret(self.s3_secret_access_key)
        )

    def missing_required(self) -> list[str]:
        """Names of production-required settings that are empty."""
        missing = []
        for name in REQUIRED_IN_PROD + REQUIRED_BY_CHANNEL[self.channel]:
            value = getattr(self, name)
            if isinstance(value, SecretStr) or value is None:
                value = _secret(value)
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
