"""Grounding check for Ask StockBook answers (mock figures)."""

from app.handlers.chat import answer_is_grounded, numbers_in


def test_numbers_in() -> None:
    assert numbers_in("₦45,000 and 18 Coke, 2.5 days.") == {"45000", "18", "2.5"}


def test_answer_must_only_use_tool_or_question_numbers() -> None:
    results = [{"summary": "Money in: ₦45,000 (cash ₦45,000).", "total": "₦45,000"}]
    assert answer_is_grounded("You made ₦45,000.", "how much last 7 days?", results)
    assert answer_is_grounded("In the last 7 days: ₦45,000.", "how much last 7 days?", results)
    assert not answer_is_grounded("You made ₦46,000.", "how much?", results)
    assert not answer_is_grounded("About ₦6,428 a day.", "how much?", results)
    assert not answer_is_grounded("", "how much?", results)
