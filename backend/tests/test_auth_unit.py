"""Owner accounts: pure parts (tokens, codes, phones, limits, chat commands). No database."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app import auth
from app.handlers.team import TeamCommand, parse_team_command

SECRET = "test-session-secret-0123456789"  # mock secret for tests only
NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)


def test_token_round_trip() -> None:
    token = auth.make_token(
        {"sid": "x", "exp": int((NOW + timedelta(hours=1)).timestamp())}, SECRET
    )
    assert auth.read_token(token, SECRET, NOW)["sid"] == "x"


def test_token_rejects_tampering_wrong_secret_and_expiry() -> None:
    good = auth.make_token({"sid": "x", "exp": int((NOW + timedelta(hours=1)).timestamp())}, SECRET)
    version, _body, sig = good.split(".")
    forged = auth.make_token({"sid": "y", "exp": 9_999_999_999}, "other-secret-0123456789")
    assert auth.read_token(f"{version}.{forged.split('.')[1]}.{sig}", SECRET, NOW) is None
    assert auth.read_token(good, "another-secret-0123456789", NOW) is None
    assert auth.read_token(good, SECRET, NOW + timedelta(hours=2)) is None
    assert auth.read_token("garbage", SECRET, NOW) is None
    assert auth.read_token("v2." + good.split(".", 1)[1], SECRET, NOW) is None


def test_codes_are_six_digits_and_hashed_per_person() -> None:
    codes = {auth.make_code() for _ in range(200)}
    assert all(len(c) == 6 and c.isdigit() for c in codes)
    a, b = uuid.uuid4(), uuid.uuid4()
    assert auth.hash_code("123456", a, SECRET) != auth.hash_code("123456", b, SECRET)
    assert "123456" not in auth.hash_code("123456", a, SECRET)


def test_phone_cleaning_and_masking() -> None:
    assert auth.clean_phone("0803 123 4567") == "2348031234567"
    assert auth.clean_phone("+234 803-123-4567") == "2348031234567"
    with pytest.raises(auth.AuthError):
        auth.clean_phone("12345")
    assert auth.mask_phone("2348031234567") == "+234 803 *** 4567"


def test_names_are_trimmed_and_bounded() -> None:
    assert auth.clean_name("  Mama   Ngozi  ", "name") == "Mama Ngozi"
    with pytest.raises(auth.AuthError):
        auth.clean_name("x", "name")


def test_rate_limiter_window() -> None:
    lim = auth.RateLimiter()
    assert all(lim.allow("k", 3, 60, now=t) for t in (0, 1, 2))
    assert not lim.allow("k", 3, 60, now=3)
    assert lim.allow("other", 3, 60, now=3)
    assert lim.allow("k", 3, 60, now=61)  # the first hit has left the window


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("team", TeamCommand("list")),
        ("/staff", TeamCommand("list")),
        ("add Musa 0803 123 4567", TeamCommand("add", "Musa", "0803 123 4567")),
        ("Add staff Mama Ada, 08031234567", TeamCommand("add", "Mama Ada", "08031234567")),
        ("remove Musa", TeamCommand("remove", "Musa")),
        ("delete staff Mama Ada", TeamCommand("remove", "Mama Ada")),
        ("add 20 carton indomie", None),
        ("cash 45000", None),
        ("wetin dey finish?", None),
    ],
)
def test_parse_team_command(text: str, expected: TeamCommand | None) -> None:
    assert parse_team_command(text) == expected
