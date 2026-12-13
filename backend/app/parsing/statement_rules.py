"""Rule parsers for known statement layouts (Moniepoint, OPay, banks).

Empty on purpose until real redacted exports are in tests/fixtures/private/: layouts must
come from real files, never guessed. Until then every statement goes to statement_llm.
"""

from collections.abc import Callable

from app.schemas import StatementPage

# Each parser gets (file bytes, mime, filename) and returns a page, or None if not its layout.
Parser = Callable[[bytes, str, str], StatementPage | None]
PARSERS: list[Parser] = []


def parse_known_layout(data: bytes, mime: str, filename: str) -> StatementPage | None:
    for parser in PARSERS:
        if (page := parser(data, mime, filename)) is not None:
            return page
    return None
