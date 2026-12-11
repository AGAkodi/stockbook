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
    monkeypatch.setenv("CHANNEL", "telegram")
    monkeypatch.setenv("WA_APP_SECRET", "test-secret")
    s = Settings(_env_file=None)
    assert s.channel == "telegram"
    assert s.wa_app_secret is not None
    assert s.wa_app_secret.get_secret_value() == "test-secret"
    assert "test-secret" not in repr(s)  # secrets never print


def test_missing_required_lists_names() -> None:
    s = Settings(_env_file=None, app_env="dev")
    assert "ANTHROPIC_API_KEY" in s.missing_required()


def test_prod_refuses_missing_keys() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="prod")
