import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.config import Settings
from app.main import app


async def test_health_returns_ok() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_settings_load_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CHANNEL", "whatsapp")
    monkeypatch.setenv("WA_APP_SECRET", "test-secret")
    s = Settings(_env_file=None)
    assert s.channel == "whatsapp"
    assert s.wa_app_secret is not None
    assert s.wa_app_secret.get_secret_value() == "test-secret"
    assert "test-secret" not in repr(s)  # secrets never print


def test_missing_required_lists_names() -> None:
    s = Settings(_env_file=None, app_env="dev")
    assert "ANTHROPIC_API_KEY" in s.missing_required()


def test_http_client_logs_cannot_leak_tokens() -> None:
    """httpx logs request URLs at INFO; Telegram URLs contain the bot token."""
    import logging

    for name in ("httpx", "httpcore"):
        assert not logging.getLogger(name).isEnabledFor(logging.INFO)


def test_default_channel_is_telegram() -> None:
    assert Settings(_env_file=None).channel == "telegram"


def test_required_keys_follow_channel() -> None:
    tg = Settings(_env_file=None, channel="telegram").missing_required()
    wa = Settings(_env_file=None, channel="whatsapp").missing_required()
    assert "TELEGRAM_BOT_TOKEN" in tg and "WA_ACCESS_TOKEN" not in tg
    assert "WA_ACCESS_TOKEN" in wa and "TELEGRAM_BOT_TOKEN" not in wa


def test_prod_telegram_runs_without_whatsapp_keys() -> None:
    s = Settings(
        _env_file=None,
        app_env="prod",
        channel="telegram",
        database_url="postgresql://u:p@h/db",
        s3_endpoint="https://storage.example.test",
        s3_access_key_id="k",
        s3_secret_access_key="s",
        anthropic_api_key="x",
        telegram_bot_token="123:t",
    )
    assert s.missing_required() == []


def test_prod_refuses_missing_keys() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="prod")
