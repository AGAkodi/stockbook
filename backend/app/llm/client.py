"""The single gateway to the language models (Groq, via its OpenAI-compatible API).

Every model call goes through here: model choice, timeouts, retries with backoff, and
JSON validation against a Pydantic schema. The model only extracts structured data or
writes wording; it never produces a number that reaches a user unchecked.
"""

import asyncio
import base64
import copy
import json
import logging
from typing import Any, Literal

import openai
from openai import AsyncOpenAI
from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings

log = logging.getLogger(__name__)

Role = Literal["smart", "fast", "vision"]

_RETRYABLE = (
    openai.RateLimitError,
    openai.APITimeoutError,
    openai.APIConnectionError,
    openai.InternalServerError,
)


MAX_WAIT_S = 60.0


def _wait_for(exc: Exception, fallback: float) -> float:
    """Seconds to wait before retrying: the API's retry-after if it gave one."""
    response = getattr(exc, "response", None)
    header = response.headers.get("retry-after") if response is not None else None
    try:
        return min(float(header), MAX_WAIT_S) if header else fallback
    except ValueError:
        return fallback


class LLMError(RuntimeError):
    """The model gave no usable answer after retries. Callers fall back to a template."""


def strict_schema(model: type[BaseModel]) -> dict[str, Any]:
    """JSON schema in the strict form: every object closed, every property required.

    Optional fields stay nullable (``anyOf [..., null]``), so the model must send them,
    even if only as null.
    """
    schema = copy.deepcopy(model.model_json_schema())

    def close(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                node["additionalProperties"] = False
                node["required"] = list(node["properties"])
            for key in ("title", "default"):
                node.pop(key, None)
            for value in node.values():
                close(value)
        elif isinstance(node, list):
            for value in node:
                close(value)

    close(schema)
    return schema


def image_part(data: bytes, mime: str) -> dict[str, Any]:
    b64 = base64.b64encode(data).decode()
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}


def _parse_json(text: str) -> Any:
    """Parse model output as JSON, tolerating a ```json fence around it."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return json.loads(text)


class LLMClient:
    def __init__(self, settings: Settings, client: AsyncOpenAI | None = None) -> None:
        self.settings = settings
        key = settings.groq_api_key.get_secret_value() if settings.groq_api_key else ""
        self._client = client or AsyncOpenAI(
            api_key=key or "missing",
            base_url=settings.groq_base_url,
            timeout=settings.llm_timeout_s,
            max_retries=0,  # retries are ours, with backoff that respects rate limits
        )
        self.max_attempts = 4
        self.backoff_s = 2.0

    def model_for(self, role: Role) -> str:
        return {
            "smart": self.settings.model_smart,
            "fast": self.settings.model_fast,
            "vision": self.settings.model_vision,
        }[role]

    async def _call(self, **kwargs: Any) -> Any:
        delay = self.backoff_s
        for attempt in range(1, self.max_attempts + 1):
            try:
                return await self._client.chat.completions.create(**kwargs)
            except _RETRYABLE as exc:
                if attempt == self.max_attempts:
                    raise LLMError(f"model call failed after {attempt} tries") from exc
                wait = _wait_for(exc, delay)
                log.warning("LLM call failed (%s), retrying in %.0fs", type(exc).__name__, wait)
                await asyncio.sleep(wait)
                delay *= 2
            except openai.APIError as exc:
                raise LLMError(f"model call rejected: {type(exc).__name__}") from exc
        raise AssertionError("unreachable")

    async def extract[T: BaseModel](
        self,
        schema: type[T],
        system: str,
        user: str,
        *,
        role: Role = "fast",
        images: list[tuple[bytes, str]] | None = None,
    ) -> T:
        """Ask the model for JSON matching ``schema`` and return it validated.

        Text models use Groq's strict JSON-schema mode. The vision model gets the schema
        in the prompt and JSON mode. Either way the answer is validated here, and one
        failed validation earns one retry with the error shown to the model.
        """
        model = self.model_for(role)
        json_schema = strict_schema(schema)
        content: Any = user
        if images:
            content = [{"type": "text", "text": user}] + [image_part(b, m) for b, m in images]
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system},
            {"role": "user", "content": content},
        ]
        if role == "vision":
            messages[0]["content"] += (
                "\n\nReply with only a JSON object matching this schema:\n"
                + json.dumps(json_schema)
            )
            response_format: dict[str, Any] = {"type": "json_object"}
        else:
            response_format = {
                "type": "json_schema",
                "json_schema": {"name": schema.__name__, "strict": True, "schema": json_schema},
            }

        last_error = ""
        for _ in range(2):
            resp = await self._call(
                model=model, messages=messages, response_format=response_format, temperature=0
            )
            text = resp.choices[0].message.content or ""
            try:
                return schema.model_validate(_parse_json(text))
            except (ValueError, ValidationError) as exc:
                last_error = str(exc)[:500]
                log.warning("LLM output failed validation for %s", schema.__name__)
                messages += [
                    {"role": "assistant", "content": text},
                    {
                        "role": "user",
                        "content": f"That did not match the schema: {last_error}. "
                        "Reply again with only the corrected JSON.",
                    },
                ]
        raise LLMError(f"invalid {schema.__name__} from model: {last_error}")

    async def write(self, system: str, user: str, *, role: Role = "fast") -> str:
        """Free text (alert wording, chat replies). Callers validate what matters."""
        resp = await self._call(
            model=self.model_for(role),
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0.3,
        )
        return (resp.choices[0].message.content or "").strip()

    async def chat(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]], *, role: Role = "fast"
    ) -> Any:
        """One tool-calling turn. Returns the assistant message (content and/or tool_calls)."""
        resp = await self._call(
            model=self.model_for(role), messages=messages, tools=tools, temperature=0
        )
        return resp.choices[0].message

    async def transcribe(self, audio: bytes, filename: str, prompt: str = "") -> str:
        delay = self.backoff_s
        for attempt in range(1, self.max_attempts + 1):
            try:
                resp = await self._client.audio.transcriptions.create(
                    model=self.settings.whisper_model,
                    file=(filename, audio),
                    prompt=prompt[:800],  # Whisper reads at most ~224 tokens of prompt
                )
                return resp.text.strip()
            except _RETRYABLE as exc:
                if attempt == self.max_attempts:
                    raise LLMError("transcription failed after retries") from exc
                await asyncio.sleep(_wait_for(exc, delay))
                delay *= 2
            except openai.APIError as exc:
                raise LLMError(f"transcription rejected: {type(exc).__name__}") from exc
        raise AssertionError("unreachable")


_client: LLMClient | None = None


def get_llm() -> LLMClient:
    global _client
    if _client is None:
        _client = LLMClient(get_settings())
    return _client
