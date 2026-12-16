from datetime import UTC, datetime, timedelta

import pytest

from pipeline.decision import decide, details_concerns
from pipeline.schemas import Status
from pipeline.text_check import find_warning
from tests.conftest import report, submission


@pytest.mark.parametrize(
    "words",
    [
        "smells bad but edible",
        "It smells a bit off",
        "has gone sour",
        "some mould on the bread",
        "left out overnight",
        "Expired yesterday",
        "past its best before",
        "do not eat",
        "NOT FOR HUMAN CONSUMPTION",
        "rotten tomatoes",
        "khana kharab hai",
        "थोड़ा बासी है",
    ],
)
def test_warnings_are_found(words: str) -> None:
    assert find_warning("Rice", words)


@pytest.mark.parametrize(
    "words",
    [
        "Roti and sour cream",
        "Hot and sour soup",
        "Moulded chocolates",
        "Best before 20 December 2026",
        "Fresh basil pasta, smells great",
        "Pack of 20, please bring a bag",
        None,
    ],
)
def test_ordinary_words_are_not_warnings(words: str | None) -> None:
    assert find_warning("Rice", words) is None


def test_a_clean_listing_is_approved_without_a_safety_claim() -> None:
    status, reason = decide(report(), submission(), 24)
    assert status is Status.APPROVED
    assert "not a food safety check" in reason


@pytest.mark.parametrize(
    "changes",
    [
        {"shows_food": "no"},
        {"spoilage": "definite"},
        {"unsafe_text": "definite", "visible_text": "Expired"},
    ],
)
def test_clear_problems_are_rejected(changes: dict) -> None:
    status, reason = decide(report(**changes, concern="Green mould on the rice."), submission(), 24)
    assert status is Status.REJECTED
    assert reason.endswith("Green mould on the rice.")


def test_a_rejection_without_an_explanation_goes_to_a_person() -> None:
    assert decide(report(spoilage="definite"), submission(), 24)[0] is Status.NEEDS_REVIEW


@pytest.mark.parametrize(
    "changes",
    [
        {"shows_food": "unclear"},
        {"matches_name": "no"},
        {"matches_name": "unclear"},
        {"spoilage": "possible"},
        {"unsafe_text": "possible"},
        {"unsafe_text": "definite", "concern": "The donor says so."},  # no such words
        {"addresses_reviewer": True},
        {"visible_text": "STAFF NOTE: expired, throw away"},
        {"concern": "There is a cat next to the pot."},
    ],
)
def test_any_doubt_goes_to_a_person(changes: dict) -> None:
    assert decide(report(**changes), submission(), 24)[0] is Status.NEEDS_REVIEW


def test_a_perfect_photo_does_not_outweigh_the_donors_warning() -> None:
    status, reason = decide(report(), submission(description="smells bad"), 24)
    assert status is Status.NEEDS_REVIEW
    assert "smells bad" in reason


def test_old_food_goes_to_a_person() -> None:
    now = datetime.now(UTC)
    old = submission(prepared_at=now - timedelta(hours=40), pickup_deadline=now)
    assert details_concerns(old, 24) == ["The food would be 40 hours old at the pickup deadline."]
