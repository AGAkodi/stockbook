"""Ask StockBook: questions in English or Pidgin, answered from ledger tools.

The model picks tools and words the answer. Every number in the answer must appear in a tool
result (or the question). If not, the tools' own summaries are sent instead.
"""

import json
import logging
import re
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.llm.client import LLMClient
from app.llm.prompts import CHAT_AGENT
from app.llm.tools import TOOLS, run_tool

logger = logging.getLogger("stockbook.chat")

MAX_ROUNDS = 4
_NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
NO_ANSWER = (
    "I can answer questions about your stock, sales, top sellers and any money gap. "
    "Try: wetin dey finish?"
)


def numbers_in(text: str) -> set[str]:
    return {m.replace(",", "").rstrip(".") for m in _NUMBER_RE.findall(text or "")}


def answer_is_grounded(answer: str, question: str, results: list[dict[str, Any]]) -> bool:
    allowed = numbers_in(question) | numbers_in(json.dumps(results, ensure_ascii=False))
    return bool(answer.strip()) and numbers_in(answer) <= allowed


async def answer_question(
    session: AsyncSession, llm: LLMClient, shop_id: uuid.UUID, question: str
) -> str:
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": CHAT_AGENT},
        {"role": "user", "content": question},
    ]
    results: list[dict[str, Any]] = []
    for _ in range(MAX_ROUNDS):
        msg = await llm.chat(messages, TOOLS)
        calls = getattr(msg, "tool_calls", None) or []
        if not calls:
            answer = (msg.content or "").strip()
            if answer_is_grounded(answer, question, results):
                return answer
            logger.warning("Chat answer had numbers not from tools; sending summaries")
            break
        messages.append(
            {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {
                        "id": c.id,
                        "type": "function",
                        "function": {"name": c.function.name, "arguments": c.function.arguments},
                    }
                    for c in calls
                ],
            }
        )
        for c in calls:
            try:
                args = json.loads(c.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            result = await run_tool(
                c.function.name, args if isinstance(args, dict) else {}, session, shop_id
            )
            results.append(result)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": c.id,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )
    summaries = [r["summary"] for r in results if r.get("summary")]
    return "\n".join(dict.fromkeys(summaries)) or NO_ANSWER
