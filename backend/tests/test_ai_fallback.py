import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.ml_pipeline import model_runtime
from app.models import Listing, Notification
from app.models.enums import AIApprovalStatus, AllocationStatus, ListingStatus
from app.services.ai_integration import (
    AIRequestError,
    AIResult,
    AIUnavailableError,
    MockAIClient,
    TextFallback,
    create_fallback,
    process_pending_listings,
)
from tests.factories import make_active_listing, make_student


class FailingClient:
    def __init__(self, error: Exception) -> None:
        self.error, self.calls = error, 0

    def submit(self, listing: Listing) -> str:
        self.calls += 1
        raise self.error

    def get_status(self, submission_id: str) -> AIResult:
        raise self.error


class BrokenFallback(TextFallback):
    def check(self, listing: Listing) -> AIResult:
        raise RuntimeError("model crashed")


def pending(db: Session, food_name: str = "Paneer Thali", **overrides) -> Listing:
    listing = make_active_listing(
        db, status=ListingStatus.PENDING_AI, food_name=food_name, **overrides
    )
    for allocation in listing.allocations:
        allocation.status = AllocationStatus.CLOSED
    db.commit()
    return listing


def test_models_load() -> None:
    assert model_runtime.allergen_model_available()
    assert model_runtime.ner_model_available()


@pytest.mark.parametrize("error", [AIUnavailableError("down"), AIRequestError("HTTP 400")])
@pytest.mark.parametrize(
    ("food_name", "description", "opinion"),
    [
        ("Paneer Thali", None, "looks fine"),
        ("Paneer curry", "smells bad, two days old", "looks fine"),
        ("Paneer Thali", "paneer, smells spoiled", "is not sure"),
        ("Mystery item", "some stuff", "is not sure"),
    ],
)
def test_fallback_never_publishes_and_leaves_a_note_for_the_admin(
    db: Session, error: Exception, food_name: str, description: str | None, opinion: str
) -> None:
    make_student(db)
    listing = pending(db, food_name, description=description)
    process_pending_listings(db, FailingClient(error), TextFallback())
    db.refresh(listing)
    assert listing.status is ListingStatus.PENDING_AI
    assert listing.ai_approval_status is AIApprovalStatus.NEEDS_REVIEW
    assert opinion in listing.ai_review_note
    assert db.scalars(select(Notification)).all() == []


def test_every_listing_is_checked_but_a_dead_pipeline_is_tried_once(db: Session) -> None:
    listings = [pending(db), pending(db, "Chicken Biryani")]
    client = FailingClient(AIUnavailableError("down"))
    process_pending_listings(db, client, TextFallback())
    assert client.calls == 1
    for listing in listings:
        db.refresh(listing)
        assert listing.ai_approval_status is AIApprovalStatus.NEEDS_REVIEW


@pytest.mark.parametrize(
    ("answer", "status"),
    [
        (AIApprovalStatus.APPROVED, ListingStatus.ACTIVE),
        (AIApprovalStatus.REJECTED, ListingStatus.AI_REJECTED),
    ],
)
def test_a_recovered_pipeline_can_still_decide(
    db: Session, answer: AIApprovalStatus, status: ListingStatus
) -> None:
    listing = pending(db)
    process_pending_listings(db, FailingClient(AIUnavailableError("down")), TextFallback())
    process_pending_listings(db, MockAIClient(answer), TextFallback())
    db.refresh(listing)
    assert listing.status is status


@pytest.mark.parametrize(
    "result",
    [AIApprovalStatus.REJECTED, AIApprovalStatus.NEEDS_REVIEW, AIApprovalStatus.PENDING],
)
def test_fallback_never_overrules_a_working_pipeline(db: Session, result: AIApprovalStatus) -> None:
    listing = pending(db)
    process_pending_listings(db, MockAIClient(result), TextFallback())
    db.refresh(listing)
    assert listing.status is not ListingStatus.ACTIVE
    assert listing.ai_approval_status is result


@pytest.mark.parametrize("fallback", [None, BrokenFallback()])
def test_without_a_working_fallback_the_listing_stays_pending(
    db: Session, fallback: TextFallback | None
) -> None:
    listing = pending(db)
    process_pending_listings(db, FailingClient(AIUnavailableError("down")), fallback)
    db.refresh(listing)
    assert listing.status is ListingStatus.PENDING_AI


def test_fallback_can_be_switched_off() -> None:
    values = {"database_url": "postgresql://localhost/x", "jwt_secret": "s" * 32}
    assert create_fallback(Settings(_env_file=None, **values)) is not None
    off = Settings(_env_file=None, ai_fallback_enabled=False, **values)
    assert create_fallback(off) is None
