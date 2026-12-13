"""Label statement credits and debits. Rule shortcuts first, the model only for the rest."""

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass

from app.llm.client import LLMClient
from app.llm.prompts import TXN_CLASSIFY
from app.schemas import StatementTxn, TxnLabels

UNCERTAIN_BELOW = 0.7

# (direction, pattern, label). Checked in order on "counterparty narration", lowercased.
RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("credit", re.compile(r"\b(revers\w*|refund\w*)\b"), "refund"),
    ("debit", re.compile(r"\b(revers\w*|refund\w*)\b"), "refund"),
    ("credit", re.compile(r"\b(pos|card (payment|purchase)|terminal|purchase)\b"), "sale"),
    ("debit", re.compile(r"\b(atm|cash ?out|withdrawal)\b"), "withdrawal"),
    (
        "debit",
        re.compile(r"\b(charges?|fee|vat|stamp duty|sms alert|commission|levy|maintenance)\b"),
        "expense",
    ),
    ("debit", re.compile(r"\b(airtime|data bundle|electricity|nepa|prepaid meter)\b"), "expense"),
    ("credit", re.compile(r"\bloan\b"), "loan"),
    ("debit", re.compile(r"\bloan\b"), "loan"),
]


@dataclass(frozen=True, slots=True)
class Label:
    label: str
    confidence: float
    by_rule: bool


def _text(txn: StatementTxn) -> str:
    return f"{txn.counterparty or ''} {txn.narration or ''}".lower()


def rule_label(txn: StatementTxn, suppliers: Sequence[str] = ()) -> Label | None:
    text = _text(txn)
    if txn.direction == "debit" and any(s.lower() in text for s in suppliers if s.strip()):
        return Label("supplier", 0.95, True)
    for direction, pattern, label in RULES:
        if txn.direction == direction and pattern.search(text):
            return Label(label, 0.95, True)
    return None


async def classify(
    llm: LLMClient, txns: list[StatementTxn], suppliers: Sequence[str] = ()
) -> list[Label]:
    labels: list[Label | None] = [rule_label(t, suppliers) for t in txns]
    todo = [i for i, lab in enumerate(labels) if lab is None]
    for start in range(0, len(todo), 80):  # keep each request small
        batch = todo[start : start + 80]
        rows = [
            {
                "index": i,
                "direction": txns[i].direction,
                "amount": txns[i].amount,
                "counterparty": txns[i].counterparty,
                "narration": txns[i].narration,
            }
            for i in batch
        ]
        out = await llm.extract(TxnLabels, TXN_CLASSIFY, json.dumps(rows), role="fast")
        wanted = set(batch)
        for lab in out.labels:
            if lab.index in wanted and labels[lab.index] is None:
                labels[lab.index] = Label(lab.label, lab.confidence, False)
    # Anything the model skipped stays unknown rather than guessed.
    return [lab or Label("unknown", 0.0, False) for lab in labels]


def needs_check(label: Label) -> bool:
    return label.label == "unknown" or label.confidence < UNCERTAIN_BELOW
