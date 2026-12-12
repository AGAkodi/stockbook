from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.config import Settings
from app.db import to_asyncpg_url
from app.identity import normalize_phone
from app.storage import LocalStore, get_store, media_key


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("08012345678", "2348012345678"),
        ("+234 801 234 5678", "2348012345678"),
        ("2348012345678", "2348012345678"),
        ("8012345678", "2348012345678"),
        ("002348012345678", "2348012345678"),
        ("+44 7700 900123", "447700900123"),
    ],
)
def test_normalize_phone(raw: str, expected: str) -> None:
    assert normalize_phone(raw) == expected


def test_media_key_is_safe_and_dated() -> None:
    ts = datetime(2026, 12, 11, 9, 30, tzinfo=UTC)
    key = media_key("shop-1", "wamid.HBg=/abc", ts, "audio/ogg; codecs=opus")
    assert key == "shops/shop-1/2026/12/11/wamid.HBg__abc.ogg"
    assert media_key(None, "m", ts, None, "Opay Statement.PDF").endswith("/m.pdf")
    assert media_key(None, "m", ts, None).startswith("shops/unknown/")


async def test_local_store_writes(tmp_path: Path) -> None:
    ref = await LocalStore(tmp_path).put("shops/x/a.txt", b"hi", "text/plain")
    assert ref == "local://shops/x/a.txt"
    assert (tmp_path / "shops/x/a.txt").read_bytes() == b"hi"


def test_store_choice() -> None:
    assert isinstance(get_store(Settings(_env_file=None, app_env="dev")), LocalStore)
    s3 = Settings(
        _env_file=None,
        s3_endpoint="https://storage.example.test",
        s3_access_key_id="k",
        s3_secret_access_key="s",
    )
    assert s3.storage_configured
    assert type(get_store(s3)).__name__ == "S3Store"


def test_neon_url_converted_for_asyncpg() -> None:
    raw = "postgresql://u:p@ep-x-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
    url, args = to_asyncpg_url(raw)
    assert url == "postgresql+asyncpg://u:p@ep-x-pooler.eu-central-1.aws.neon.tech/neondb"
    assert args == {"ssl": "require"}


def test_local_url_without_ssl() -> None:
    url, args = to_asyncpg_url("postgres://u:p@localhost:5432/db")
    assert url == "postgresql+asyncpg://u:p@localhost:5432/db"
    assert args == {}


def test_non_postgres_url_rejected() -> None:
    with pytest.raises(ValueError):
        to_asyncpg_url("mysql://x")
