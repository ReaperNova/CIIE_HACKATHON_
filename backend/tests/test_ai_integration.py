import json
from collections.abc import Callable

import httpx
import pytest
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Listing
from app.models.enums import AIApprovalStatus, AllocationStatus, ListingStatus
from app.services.ai_integration import (
    AIResult,
    HttpAIClient,
    MockAIClient,
    create_ai_client,
    process_pending_listings,
)
from tests.factories import make_allocation, make_listing


def settings(**overrides) -> Settings:
    values = {
        "database_url": "postgresql://localhost/x",
        "jwt_secret": "s" * 32,
        "ai_mock_mode": False,
        "ai_pipeline_url": "https://ai.test",
        "ai_pipeline_api_key": "ai-key",
        "ai_max_attempts": 3,
        "ai_retry_backoff_seconds": 0,
    }
    return Settings(_env_file=None, **(values | overrides))


def http_client(handler: Callable[[httpx.Request], httpx.Response]) -> HttpAIClient:
    return HttpAIClient(settings(), httpx.MockTransport(handler))


def pending_listing(db: Session) -> Listing:
    listing = make_listing(db)
    make_allocation(db, listing, status=AllocationStatus.CLOSED)
    db.commit()
    return listing


@pytest.mark.parametrize(
    ("result", "listing_status", "allocation_status"),
    [
        (AIApprovalStatus.APPROVED, ListingStatus.ACTIVE, AllocationStatus.ACTIVE),
        (AIApprovalStatus.REJECTED, ListingStatus.AI_REJECTED, AllocationStatus.CLOSED),
        (AIApprovalStatus.NEEDS_REVIEW, ListingStatus.PENDING_AI, AllocationStatus.CLOSED),
        (AIApprovalStatus.PENDING, ListingStatus.PENDING_AI, AllocationStatus.CLOSED),
    ],
)
def test_each_result_moves_the_listing_correctly(
    db: Session,
    result: AIApprovalStatus,
    listing_status: ListingStatus,
    allocation_status: AllocationStatus,
) -> None:
    listing = pending_listing(db)
    process_pending_listings(db, MockAIClient(result))
    db.refresh(listing)
    assert listing.status is listing_status
    assert listing.ai_approval_status is result
    assert listing.allocations[0].status is allocation_status
    assert bool(listing.ai_rejection_reason) is (result is AIApprovalStatus.REJECTED)


def test_review_can_end_in_approval(db: Session) -> None:
    listing = pending_listing(db)
    process_pending_listings(db, MockAIClient(AIApprovalStatus.NEEDS_REVIEW))
    process_pending_listings(db, MockAIClient(AIApprovalStatus.APPROVED))
    db.refresh(listing)
    assert listing.status is ListingStatus.ACTIVE


def test_http_client_follows_the_contract(db: Session) -> None:
    listing = pending_listing(db)
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.method == "POST":
            return httpx.Response(201, json={"submission_id": "sub-1", "status": "PENDING"})
        return httpx.Response(200, json={"status": "REJECTED", "reason": "Looks spoiled"})

    client = http_client(handle)
    process_pending_listings(db, client)
    process_pending_listings(db, client)

    db.refresh(listing)
    assert listing.ai_submission_id == "sub-1"
    assert listing.ai_rejection_reason == "Looks spoiled"
    assert [(r.method, r.url.path) for r in requests] == [
        ("POST", "/submissions"),
        ("GET", "/submissions/sub-1"),
    ]
    assert requests[0].headers["authorization"] == "Bearer ai-key"
    assert set(json.loads(requests[0].content)) == {
        "listing_id",
        "food_name",
        "description",
        "image_url",
        "prepared_at",
        "pickup_deadline",
        "total_quantity",
        "location",
    }


@pytest.mark.parametrize("failure", ["timeout", "connection", "http_503"])
def test_outage_retries_then_stays_pending_and_recovers(db: Session, failure: str) -> None:
    listing = pending_listing(db)
    calls = 0

    def fail(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if failure == "timeout":
            raise httpx.ReadTimeout("slow", request=request)
        if failure == "connection":
            raise httpx.ConnectError("down", request=request)
        return httpx.Response(503)

    process_pending_listings(db, http_client(fail))
    db.refresh(listing)
    assert calls == 3
    assert listing.status is ListingStatus.PENDING_AI
    assert listing.ai_submission_id is None

    process_pending_listings(db, MockAIClient(AIApprovalStatus.APPROVED))
    db.refresh(listing)
    assert listing.status is ListingStatus.ACTIVE


def test_timeout_after_submission_does_not_submit_twice(db: Session) -> None:
    listing = pending_listing(db)
    submissions = 0
    status_down = True

    def handle(request: httpx.Request) -> httpx.Response:
        nonlocal submissions
        if request.method == "POST":
            submissions += 1
            return httpx.Response(201, json={"submission_id": "sub-1"})
        if status_down:
            raise httpx.ReadTimeout("slow", request=request)
        return httpx.Response(200, json={"status": "APPROVED"})

    client = http_client(handle)
    process_pending_listings(db, client)
    status_down = False
    process_pending_listings(db, client)
    db.refresh(listing)
    assert submissions == 1
    assert listing.status is ListingStatus.ACTIVE


@pytest.mark.parametrize(
    "bad_response",
    [
        httpx.Response(400),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json={"submission_id": None}),
    ],
)
def test_one_bad_response_does_not_block_other_listings(
    db: Session, bad_response: httpx.Response
) -> None:
    bad, good = pending_listing(db), pending_listing(db)

    def handle(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, json={"status": "APPROVED"})
        if json.loads(request.content)["listing_id"] == str(bad.id):
            return bad_response
        return httpx.Response(201, json={"submission_id": "good"})

    process_pending_listings(db, http_client(handle))
    db.refresh(bad)
    db.refresh(good)
    assert bad.status is ListingStatus.PENDING_AI
    assert good.status is ListingStatus.ACTIVE


def test_unknown_status_never_publishes(db: Session) -> None:
    listing = pending_listing(db)

    def handle(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(201, json={"submission_id": "sub-1"})
        return httpx.Response(200, json={"status": "OK"})

    process_pending_listings(db, http_client(handle))
    db.refresh(listing)
    assert listing.status is ListingStatus.PENDING_AI


def test_late_approval_does_not_revive_a_closed_listing(db: Session) -> None:
    listing = pending_listing(db)

    class ClosesDuringCheck(MockAIClient):
        def get_status(self, submission_id: str) -> AIResult:
            listing.status = ListingStatus.CANCELLED
            db.commit()
            return super().get_status(submission_id)

    process_pending_listings(db, ClosesDuringCheck(AIApprovalStatus.APPROVED))
    db.refresh(listing)
    assert listing.status is ListingStatus.CANCELLED
    assert listing.allocations[0].status is AllocationStatus.CLOSED


def test_client_is_chosen_by_configuration() -> None:
    assert isinstance(create_ai_client(settings(ai_mock_mode=True)), MockAIClient)
    assert isinstance(create_ai_client(settings()), HttpAIClient)
    with pytest.raises(RuntimeError, match="AI_PIPELINE_URL"):
        create_ai_client(settings(ai_pipeline_url=""))
