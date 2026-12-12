"""Match a spoken or written item name to the shop's item list (aliases + fuzzy match)."""

import re
from dataclasses import dataclass
from decimal import Decimal

from rapidfuzz import fuzz, process

MATCH_THRESHOLD = 80  # rapidfuzz score, 0..100

# Spoken units -> canonical pack words. Anything else is treated as single units.
_UNIT_WORDS = {
    "carton": "carton",
    "cartons": "carton",
    "ctn": "carton",
    "ctns": "carton",
    "crate": "crate",
    "crates": "crate",
    "bag": "bag",
    "bags": "bag",
    "sack": "bag",
    "sacks": "bag",
    "pack": "pack",
    "packs": "pack",
    "packet": "pack",
    "pkt": "pack",
    "dozen": "dozen",
}


@dataclass(frozen=True, slots=True)
class ItemRef:
    id: object
    name: str
    unit: str
    units_per_pack: int
    aliases: tuple[str, ...]


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s.lower())).strip()


def match_item(name: str, items: list[ItemRef]) -> tuple[ItemRef | None, int]:
    """Best item for ``name`` and its score. Exact name/alias wins; else fuzzy above threshold."""
    target = _norm(name)
    if not target:
        return None, 0
    choices: dict[str, ItemRef] = {}
    for item in items:
        for label in (item.name, *item.aliases):
            choices.setdefault(_norm(label), item)
    if target in choices:
        return choices[target], 100
    best = process.extractOne(target, list(choices), scorer=fuzz.token_set_ratio)
    if best is None or best[1] < MATCH_THRESHOLD:
        return None, int(best[1]) if best else 0
    return choices[best[0]], int(best[1])


def canonical_unit(unit: str | None) -> str:
    return _UNIT_WORDS.get(_norm(unit or ""), "unit")


def to_base_units(quantity: Decimal, unit: str | None, item: ItemRef) -> Decimal | None:
    """Convert a spoken quantity to base units. None if the unit can't be converted safely.

    "20 carton" of an item sold in cartons of 40 -> 800. A pack word that doesn't match the
    item's own pack (e.g. "bag" of Coke) is ambiguous, so it returns None and we ask.
    """
    u = canonical_unit(unit)
    if u == "unit":
        return quantity
    if u == "dozen":
        return quantity * 12
    if u == item.unit or (u == "pack" and item.unit in ("carton", "pack")):
        return quantity * item.units_per_pack
    return None
