"""Shared test helpers. Everything here is clearly labelled mock data for tests only."""

import hashlib
import hmac
import json
from typing import Any

import pytest

from app.config import Settings

TEST_APP_SECRET = "test-app-secret"
TEST_VERIFY_TOKEN = "test-verify-token"


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        wa_app_secret=TEST_APP_SECRET,
        wa_verify_token=TEST_VERIFY_TOKEN,
        wa_access_token="test-access-token",
        wa_phone_number_id="1111",
        wa_alert_template="stockbook_alert",
        telegram_bot_token="123:test",
    )


def sign(body: bytes, secret: str = TEST_APP_SECRET) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def wa_payload(*messages: dict[str, Any], name: str = "Test User") -> dict[str, Any]:
    """Build a WhatsApp webhook payload (shape per Meta docs) around mock messages."""
    sender = messages[0]["from"] if messages else "2348000000000"
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "WABA_ID",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {"phone_number_id": "1111"},
                            "contacts": [{"profile": {"name": name}, "wa_id": sender}],
                            "messages": list(messages),
                        },
                    }
                ],
            }
        ],
    }


def wa_msg(kind: str, mid: str = "wamid.TEST1", sender: str = "2348000000001", **body: Any):
    return {"from": sender, "id": mid, "timestamp": "1765450000", "type": kind, **body}


def dumps(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload).encode()
