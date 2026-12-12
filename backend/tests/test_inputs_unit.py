"""Pure Phase 2 logic: cash parsing, item matching, unit conversion, reply parsing.

All item data here is mock data for tests only.
"""

import io
import uuid
from decimal import Decimal

import pytest
from PIL import Image

from app.fmt import day_label, naira, qty
from app.handlers.cash import parse_cash
from app.handlers.restocks import parse_price_reply, plan_lines
from app.handlers.shelf import match_counts, parse_corrections, shrink_image
from app.item_match import ItemRef, canonical_unit, match_item, to_base_units
from app.llm.client import strict_schema
from app.schemas import PhotoReading, RestockLine, RestockLines, ShelfCount, TextIntent
from app.speech import speech_hint

INDOMIE = ItemRef(uuid.uuid4(), "Indomie Chicken 70g", "carton", 40, ("indomie", "noodles"))
COKE = ItemRef(uuid.uuid4(), "Coca-Cola 35cl", "crate", 24, ("coke", "coca cola"))
FANTA = ItemRef(uuid.uuid4(), "Fanta Orange 35cl", "crate", 24, ("fanta",))
PEAK = ItemRef(uuid.uuid4(), "Peak Milk 160g", "carton", 48, ("peak", "peak milk"))
RICE = ItemRef(uuid.uuid4(), "Local Rice (per kg)", "bag", 50, ("rice",))
ITEMS = [INDOMIE, COKE, FANTA, PEAK, RICE]


@pytest.mark.parametrize(
    ("text", "amount"),
    [
        ("45000", "45000"),
        ("45,000", "45000"),
        ("cash 45000", "45000"),
        ("Cash: 45k", "45000"),
        ("cash na 45,500", "45500"),
        ("₦84,000", "84000"),
        ("today cash 12.5k", "12500"),
        ("45000 naira", "45000"),
        ("cash 1250.50", "1250.50"),
    ],
)
def test_parse_cash_accepts(text: str, amount: str) -> None:
    assert parse_cash(text) == Decimal(amount)


@pytest.mark.parametrize(
    "text",
    ["", "hello", "20 carton indomie", "cash", "0", "1", "2", "99", "cash 999999999", "Coke 18"],
)
def test_parse_cash_rejects(text: str) -> None:
    assert parse_cash(text) is None


def test_naira_and_qty_formatting() -> None:
    assert naira(Decimal("84000")) == "₦84,000"
    assert naira(Decimal("1250.5")) == "₦1,250.50"
    assert naira(Decimal("-3000")) == "-₦3,000"
    assert qty(Decimal("800.00")) == "800" and qty(2.5) == "2.5"
    from datetime import date

    assert day_label(date(2026, 12, 12)) == "Sat 12 Dec"


@pytest.mark.parametrize(
    ("said", "expected"),
    [
        ("Indomie", INDOMIE),
        ("coke", COKE),
        ("Coca cola", COKE),
        ("peak milk", PEAK),
        ("Fanta orange", FANTA),
        ("indomie chicken", INDOMIE),
    ],
)
def test_match_item(said: str, expected: ItemRef) -> None:
    item, score = match_item(said, ITEMS)
    assert item == expected and score >= 80


@pytest.mark.parametrize("said", ["Golden Morn", "Bournvita", ""])
def test_unknown_items_do_not_match(said: str) -> None:
    assert match_item(said, ITEMS)[0] is None


def test_unit_conversion() -> None:
    assert canonical_unit("Cartons") == "carton" and canonical_unit("bottles") == "unit"
    assert to_base_units(Decimal(20), "carton", INDOMIE) == 800
    assert to_base_units(Decimal(10), "crates", COKE) == 240
    assert to_base_units(Decimal(5), "bottle", COKE) == 5
    assert to_base_units(Decimal(2), "dozen", COKE) == 24
    assert to_base_units(Decimal(1), "bag", COKE) is None  # ambiguous: ask, don't guess


def test_plan_lines_matches_converts_and_costs() -> None:
    lines = [
        RestockLine(item_name="Indomie", quantity=20, unit="carton", total_cost=182000),
        RestockLine(item_name="coke", quantity=10, unit="crate"),
        RestockLine(item_name="Golden Morn", quantity=2, unit="carton"),
        RestockLine(item_name="coke", quantity=1, unit="bag"),
    ]
    p = plan_lines(lines, ITEMS)
    assert (p[0].item, p[0].base_qty, p[0].unit_cost) == (INDOMIE, 800, Decimal("227.50"))
    assert (p[1].item, p[1].base_qty, p[1].unit_cost) == (COKE, 240, None)
    assert p[2].item is None
    assert p[3].item == COKE and p[3].base_qty is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1500", (Decimal(1500), None)),
        ("₦1,500", (Decimal(1500), None)),
        ("1.5k x 12", (Decimal(1500), 12)),
        ("1500, 12", (Decimal(1500), 12)),
        ("1500 per 24", (Decimal(1500), 24)),
        ("hello", None),
        ("0", None),
    ],
)
def test_parse_price_reply(text: str, expected) -> None:
    assert parse_price_reply(text) == expected


def test_parse_corrections() -> None:
    assert parse_corrections("Coke 18") == [("Coke", 18)]
    assert parse_corrections("Coke 18, Fanta: 6\npeak milk 30") == [
        ("Coke", 18),
        ("Fanta", 6),
        ("peak milk", 30),
    ]
    assert parse_corrections("what is my stock") is None
    assert parse_corrections("ok") is None


def test_match_counts_sums_duplicates_and_reports_unknown() -> None:
    counts = [
        ShelfCount(item_name="Coca-Cola 35cl", count=10, confidence=0.9),
        ShelfCount(item_name="Coke", count=4, confidence=0.6),
        ShelfCount(item_name="Bournvita", count=3, confidence=0.9),
    ]
    matched, unmatched = match_counts(counts, ITEMS)
    item, n, conf = matched[COKE.id]
    assert (item, n, conf) == (COKE, 14, 0.6)
    assert unmatched == ["Bournvita"]


def test_shrink_image_caps_size_and_outputs_jpeg() -> None:
    buf = io.BytesIO()
    Image.new("RGB", (3000, 2000), "white").save(buf, "PNG")
    data, mime = shrink_image(buf.getvalue())
    img = Image.open(io.BytesIO(data))
    assert mime == "image/jpeg" and max(img.size) == 1024


@pytest.mark.parametrize("model", [RestockLines, TextIntent, PhotoReading])
def test_llm_schemas_have_strict_form(model) -> None:
    schema = strict_schema(model)
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])


def test_speech_hint_lists_names_once() -> None:
    hint = speech_hint([INDOMIE, COKE])
    assert "Indomie Chicken 70g" in hint and hint.count("coke") == 1
