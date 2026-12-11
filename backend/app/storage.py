"""Media storage: Cloudflare R2 in production, local folder as a dev fallback."""

import asyncio
import mimetypes
import re
from datetime import datetime
from pathlib import Path
from typing import Protocol

from app.config import Settings

LOCAL_MEDIA_DIR = Path(__file__).resolve().parent.parent / ".media"

_EXTRA_EXT = {"audio/ogg": ".ogg", "audio/opus": ".ogg", "image/jpeg": ".jpg", "audio/mpeg": ".mp3"}


class MediaStore(Protocol):
    async def put(self, key: str, data: bytes, mime: str | None) -> str:
        """Store bytes and return a source_ref string."""
        ...


def media_key(
    shop_id: object | None,
    message_id: str,
    ts: datetime,
    mime: str | None,
    filename: str | None = None,
) -> str:
    """shops/<shop or unknown>/YYYY/MM/DD/<message id><ext>, safe for any object store."""
    ext = Path(filename).suffix.lower() if filename else ""
    if not ext and mime:
        base = mime.split(";")[0].strip()
        ext = _EXTRA_EXT.get(base) or mimetypes.guess_extension(base) or ""
    safe_id = re.sub(r"[^A-Za-z0-9._-]", "_", message_id)[:120]
    return f"shops/{shop_id or 'unknown'}/{ts:%Y/%m/%d}/{safe_id}{ext}"


class R2Store:
    def __init__(self, settings: Settings) -> None:
        import boto3

        assert settings.r2_access_key_id and settings.r2_secret_access_key
        self._bucket = settings.r2_bucket
        self._s3 = boto3.client(
            "s3",
            endpoint_url=f"https://{settings.r2_account_id}.r2.cloudflarestorage.com",
            aws_access_key_id=settings.r2_access_key_id.get_secret_value(),
            aws_secret_access_key=settings.r2_secret_access_key.get_secret_value(),
            region_name="auto",
        )

    async def put(self, key: str, data: bytes, mime: str | None) -> str:
        await asyncio.to_thread(
            self._s3.put_object,
            Bucket=self._bucket,
            Key=key,
            Body=data,
            ContentType=mime or "application/octet-stream",
        )
        return f"r2://{self._bucket}/{key}"


class LocalStore:
    def __init__(self, root: Path = LOCAL_MEDIA_DIR) -> None:
        self._root = root

    async def put(self, key: str, data: bytes, mime: str | None) -> str:
        path = self._root / key
        await asyncio.to_thread(path.parent.mkdir, parents=True, exist_ok=True)
        await asyncio.to_thread(path.write_bytes, data)
        return f"local://{key}"


def get_store(settings: Settings) -> MediaStore:
    if settings.r2_configured:
        return R2Store(settings)
    if settings.app_env == "prod":
        raise RuntimeError("R2 is not configured")
    return LocalStore()
