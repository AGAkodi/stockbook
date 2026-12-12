"""Application settings, loaded from environment variables and backend/.env."""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Keys the app cannot run in production without (CLAUDE.md "Environment").
REQUIRED_IN_PROD: tuple[str, ...] = (
    "database_url",
    "r2_account_id",
    "r2_access_key_id",
    "r2_secret_access_key",
    "anthropic_api_key",
)
# Extra keys needed only by the active chat channel.
REQUIRED_BY_CHANNEL: dict[str, tuple[str, ...]] = {
    "telegram": ("telegram_bot_token",),
    "whatsapp": ("wa_phone_number_id", "wa_access_token", "wa_verify_token", "wa_app_secret"),
}


def _secret(value: SecretStr | None) -> str:
    return value.get_secret_value() if value else ""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Core
    app_env: Literal["dev", "test", "prod"] = "dev"
    timezone: str = "Africa/Lagos"
    database_url: SecretStr | None = None
    database_url_direct: SecretStr | None = None

    # Cloudflare R2
    r2_account_id: str = ""
    r2_access_key_id: SecretStr | None = None
    r2_secret_access_key: SecretStr | None = None
    r2_bucket: str = "stockbook-media"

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
    channel: Literal["whatsapp", "telegram"] = "telegram"  # demo runs on Telegram

    # Demo
    demo_shop_phone: str = ""
    demo_staff_phone: str = ""

    @property
    def r2_configured(self) -> bool:
        return bool(
            self.r2_account_id
            and _secret(self.r2_access_key_id)
            and _secret(self.r2_secret_access_key)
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
