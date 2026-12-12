"""Formatting and local-time helpers shared by handlers."""

from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from app.config import get_settings


def naira(amount: Decimal | int) -> str:
    """₦ with thousands separators; kobo only when there are any (₦84,000, ₦1,250.50)."""
    value = Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value == value.to_integral_value():
        return f"{sign}₦{int(value):,}"
    return f"{sign}₦{value:,.2f}"


def qty(value: Decimal | int | float) -> str:
    """Quantities without trailing zeros: 20, 2.5."""
    d = Decimal(str(value)).normalize()
    return f"{d:f}" if d != d.to_integral_value() else f"{int(d):,}"


def local_tz() -> ZoneInfo:
    return ZoneInfo(get_settings().timezone)


def local_today(now: datetime | None = None) -> date:
    return (now or datetime.now(local_tz())).astimezone(local_tz()).date()


def day_label(d: date) -> str:
    """'Sat 12 Dec' (portable: no platform-specific strftime flags)."""
    return f"{d:%a} {d.day} {d:%b}"
