"""Voice note -> text (Whisper on Groq), primed with the shop's item names."""

from app.item_match import ItemRef
from app.llm.client import LLMClient
from app.llm.prompts import SPEECH_HINT

_EXT = {"audio/ogg": "ogg", "audio/mpeg": "mp3", "audio/mp4": "m4a", "audio/wav": "wav"}


def speech_hint(items: list[ItemRef]) -> str:
    names: list[str] = []
    for item in items:
        names.append(item.name)
        names += list(item.aliases[:2])
    return SPEECH_HINT.format(items=", ".join(dict.fromkeys(names)))


async def transcribe(llm: LLMClient, audio: bytes, mime: str | None, items: list[ItemRef]) -> str:
    ext = _EXT.get((mime or "").split(";")[0].strip(), "ogg")
    return await llm.transcribe(audio, f"voice.{ext}", prompt=speech_hint(items))
