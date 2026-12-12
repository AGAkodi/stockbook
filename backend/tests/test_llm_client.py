"""LLM client tests with a fake OpenAI-compatible client (mock data, clearly labelled)."""

from types import SimpleNamespace
from typing import Any

import httpx
import openai
import pytest
from pydantic import BaseModel

from app.config import Settings
from app.llm.client import LLMClient, LLMError, strict_schema


class Line(BaseModel):
    item_name: str
    quantity: float
    cost: float | None = None


class Lines(BaseModel):
    lines: list[Line]


def _resp(text: str) -> Any:
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


class FakeCompletions:
    def __init__(self, outputs: list[Any]) -> None:
        self.outputs = outputs
        self.calls: list[dict[str, Any]] = []

    async def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        out = self.outputs.pop(0)
        if isinstance(out, Exception):
            raise out
        return _resp(out)


def _client(outputs: list[Any]) -> tuple[LLMClient, FakeCompletions]:
    comp = FakeCompletions(outputs)
    fake = SimpleNamespace(chat=SimpleNamespace(completions=comp))
    c = LLMClient(Settings(_env_file=None), client=fake)  # type: ignore[arg-type]
    c.backoff_s = 0
    return c, comp


def _rate_limit() -> openai.RateLimitError:
    req = httpx.Request("POST", "https://api.groq.test/v1/chat/completions")
    return openai.RateLimitError("slow down", response=httpx.Response(429, request=req), body=None)


def test_strict_schema_closes_objects_and_requires_all() -> None:
    s = strict_schema(Lines)
    line = s["$defs"]["Line"]
    assert line["additionalProperties"] is False
    assert set(line["required"]) == {"item_name", "quantity", "cost"}
    assert s["additionalProperties"] is False


async def test_extract_validates_and_uses_strict_mode() -> None:
    c, comp = _client(['{"lines":[{"item_name":"Indomie","quantity":20,"cost":null}]}'])
    out = await c.extract(Lines, "sys", "I buy 20 carton Indomie")
    assert out.lines[0].item_name == "Indomie"
    fmt = comp.calls[0]["response_format"]
    assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"] is True
    assert comp.calls[0]["model"] == "openai/gpt-oss-20b"


async def test_extract_retries_once_on_invalid_json_then_succeeds() -> None:
    c, comp = _client(["not json", '{"lines":[]}'])
    out = await c.extract(Lines, "sys", "x")
    assert out.lines == []
    assert "did not match" in comp.calls[1]["messages"][-1]["content"]


async def test_extract_gives_up_after_two_invalid_answers() -> None:
    c, _ = _client(['{"lines": 5}', '{"wrong": 1}'])
    with pytest.raises(LLMError):
        await c.extract(Lines, "sys", "x")


async def test_vision_uses_json_mode_with_schema_in_prompt_and_image() -> None:
    c, comp = _client(['```json\n{"lines":[]}\n```'])
    await c.extract(Lines, "sys", "count", role="vision", images=[(b"\x89PNG", "image/png")])
    call = comp.calls[0]
    assert call["model"] == "qwen/qwen3.8-27b"
    assert call["response_format"] == {"type": "json_object"}
    assert '"additionalProperties": false' in call["messages"][0]["content"]
    parts = call["messages"][1]["content"]
    assert parts[1]["image_url"]["url"].startswith("data:image/png;base64,")


async def test_rate_limits_are_retried_with_backoff() -> None:
    c, comp = _client([_rate_limit(), _rate_limit(), '{"lines":[]}'])
    await c.extract(Lines, "sys", "x")
    assert len(comp.calls) == 3


async def test_persistent_rate_limit_raises_llm_error() -> None:
    c, _ = _client([_rate_limit()] * 4)
    with pytest.raises(LLMError):
        await c.extract(Lines, "sys", "x")
