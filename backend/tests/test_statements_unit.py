"""Statement logic that doesn't need a real export: totals, rules, reply parsing, chunking.

Every transaction here is MOCK data made up for tests. Layout-specific parsers are tested
only against real redacted exports (tests/fixtures/private/), which aren't in yet.
"""

import io
from datetime import datetime
from decimal import Decimal

import pandas as pd
import pytest

from app.handlers.statements import parse_labels
from app.ledger import money, txn_timestamp
from app.parsing.classify import Label, classify, needs_check, rule_label
from app.parsing.statement_llm import UnreadableStatement, chunks, merge, statement_text
from app.parsing.totals_check import Printed, check_totals
from app.schemas import StatementPage, StatementTxn, TxnLabel, TxnLabels


def txn(direction: str, amount: float, narration: str = "", counterparty: str | None = None):
    return StatementTxn(
        date="2026-12-10",
        time="14:05",
        amount=amount,
        direction=direction,
        counterparty=counterparty,
        narration=narration,
    )


# --- totals_check -----------------------------------------------------------------------


def test_totals_match_within_half_percent() -> None:
    r = check_totals(
        Decimal("100000"), Decimal("40000"), Printed(Decimal("100400"), Decimal("40000"))
    )
    assert r.ok and r.basis == "totals"


def test_totals_mismatch_over_half_percent_fails() -> None:
    r = check_totals(Decimal("100000"), Decimal("40000"), Printed(Decimal("101000"), None))
    assert not r.ok and r.worst_gap_pct == Decimal("1000") / Decimal("101000")


def test_balances_used_when_no_totals() -> None:
    printed = Printed(opening_balance=Decimal("5000"), closing_balance=Decimal("65000"))
    assert check_totals(Decimal("100000"), Decimal("40000"), printed).ok
    assert not check_totals(Decimal("90000"), Decimal("40000"), printed).ok


def test_nothing_printed_passes_but_says_so() -> None:
    r = check_totals(Decimal("1"), Decimal("0"), Printed())
    assert r.ok and r.basis == "none"


# --- classification rules ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("t", "label"),
    [
        (txn("credit", 2500, "POS PURCHASE TERMINAL 2KM0"), "sale"),
        (txn("credit", 2500, "Card payment"), "sale"),
        (txn("debit", 50, "SMS ALERT CHARGES"), "expense"),
        (txn("debit", 10, "Stamp Duty"), "expense"),
        (txn("debit", 20000, "ATM WITHDRAWAL"), "withdrawal"),
        (txn("credit", 3000, "REVERSAL of failed trf"), "refund"),
        (txn("credit", 50000, "LOAN DISBURSEMENT"), "loan"),
    ],
)
def test_rule_shortcuts(t: StatementTxn, label: str) -> None:
    got = rule_label(t)
    assert got is not None and got.label == label and got.by_rule


def test_known_supplier_debit_is_supplier() -> None:
    t = txn("debit", 180000, "Transfer to MOCK DISTRIBUTORS LTD")
    assert rule_label(t, ["Mock Distributors"]).label == "supplier"  # type: ignore[union-attr]
    assert rule_label(txn("credit", 5000, "Transfer from ADA")) is None


class FakeLLM:
    def __init__(self, out: TxnLabels) -> None:
        self.out, self.asked = out, []

    async def extract(self, schema, system, user, *, role="fast", images=None):
        self.asked.append(user)
        return self.out


async def test_model_only_sees_rows_rules_cannot_label() -> None:
    txns = [
        txn("credit", 2500, "POS PURCHASE"),
        txn("credit", 5000, "Trf from ADA"),
        txn("debit", 9000, "Trf to MAMA"),
    ]
    llm = FakeLLM(
        TxnLabels(
            labels=[
                TxnLabel(index=1, label="sale", confidence=0.8),
                TxnLabel(
                    index=0, label="personal", confidence=0.9
                ),  # ignored: rule already decided
                TxnLabel(index=7, label="sale", confidence=0.9),  # ignored: no such row
            ]
        )
    )
    labels = await classify(llm, txns)  # type: ignore[arg-type]
    assert [lab.label for lab in labels] == ["sale", "sale", "unknown"]
    assert '"index": 0' not in llm.asked[0] and '"index": 1' in llm.asked[0]
    assert needs_check(labels[2]) and not needs_check(labels[1])
    assert needs_check(Label("sale", 0.5, False))


# --- replies, chunking, file reading ----------------------------------------------------


def test_parse_labels() -> None:
    assert parse_labels("1 sale, 2 personal", 3) == {0: "sale", 1: "personal"}
    assert parse_labels("3-supplier", 3) == {2: "supplier"}
    assert parse_labels("4 sale", 3) is None
    assert parse_labels("1 banana", 3) is None
    assert parse_labels("hello", 3) is None


def test_chunks_never_split_a_line() -> None:
    text = "".join(f"row {i} " + "x" * 50 + "\n" for i in range(100))
    parts = chunks(text, size=500)
    assert "".join(parts) == text and all(p.endswith("\n") for p in parts)


def test_merge_takes_opening_first_and_closing_last() -> None:
    a = StatementPage(
        provider="opay",
        transactions=[txn("credit", 1)],
        opening_balance=10,
        closing_balance=None,
        total_credits=None,
        total_debits=None,
    )
    b = StatementPage(
        provider="unknown",
        transactions=[txn("debit", 2)],
        opening_balance=99,
        closing_balance=9,
        total_credits=None,
        total_debits=None,
    )
    m = merge([a, b])
    assert (m.provider, m.opening_balance, m.closing_balance, len(m.transactions)) == (
        "opay",
        10,
        9,
        2,
    )


def test_statement_text_reads_csv_and_excel() -> None:
    csv = b"Date,Narration,Credit\n2026-12-10,POS PURCHASE,2500\n2026-12-10,Trf from ADA,5000\n"
    assert "POS PURCHASE" in statement_text(csv, "text/csv", "mock.csv")
    buf = io.BytesIO()
    pd.DataFrame({"Narration": ["POS PURCHASE", "SMS ALERT"], "Amount": [2500, 50]}).to_excel(
        buf, index=False
    )
    assert "SMS ALERT" in statement_text(buf.getvalue(), "application/vnd.ms-excel", "mock.xlsx")


def test_unreadable_files_raise_a_clear_error() -> None:
    with pytest.raises(UnreadableStatement):
        statement_text(b"%PDF-broken", "application/pdf", "x.pdf")
    with pytest.raises(UnreadableStatement):
        statement_text(b"hi", "text/csv", "x.csv")


def test_txn_timestamp_is_lagos_time_and_money_is_decimal() -> None:
    ts = txn_timestamp(txn("credit", 1))
    assert ts.utcoffset().total_seconds() == 3600 and ts.hour == 14  # type: ignore[union-attr]
    assert txn_timestamp(StatementTxn(date="2026-12-10", amount=1, direction="credit")) == (
        datetime.fromisoformat("2026-12-10T00:00:00+01:00")
    )
    assert money(0.1 + 0.2) == Decimal("0.30")
