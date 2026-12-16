"""Adapter for the external AI pipeline (docs/MASTER_PROMPT.md, section 10).

Everything that depends on the AI team's contract stays in this file. Approval never means
that food is certified safe.
"""

import logging
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import httpx
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Listing
from app.models.enums import AIApprovalStatus, AllocationStatus, ListingStatus
from app.services.notification import notify_new_food

logger = logging.getLogger(__name__)


class AIRequestError(Exception):
    """The pipeline refused or garbled one request. Other listings may still work."""


class AIUnavailableError(Exception):
    """The pipeline could not be reached after every attempt."""


@dataclass(frozen=True)
class AIResult:
    status: AIApprovalStatus
    reason: str | None = None


class AIClient(Protocol):
    def submit(self, listing: Listing) -> str:
        """Send the listing and return the submission id."""

    def get_status(self, submission_id: str) -> AIResult: ...


class MockAIClient:
    """Gives every listing the result set in AI_MOCK_RESULT."""

    def __init__(self, result: AIApprovalStatus) -> None:
        self._result = result

    def submit(self, listing: Listing) -> str:
        return f"mock-{listing.id}"

    def get_status(self, submission_id: str) -> AIResult:
        rejected = self._result is AIApprovalStatus.REJECTED
        return AIResult(self._result, "Rejected by the mock AI check." if rejected else None)


class TextFallback:
    """Checks the donor's words with the bundled text pipeline. It never sees the photo, and
    never rejects: anything it is unsure about stays NEEDS_REVIEW, which is not published."""

    def check(self, listing: Listing) -> AIResult:
        # Imported here because scikit-learn is slow to load and rarely needed.
        from app.ml_pipeline.detect import detect
        from app.ml_pipeline.schemas import DetectRequest

        request = DetectRequest(food_name=listing.food_name, description=listing.description)
        result = detect(request)
        return AIResult(AIApprovalStatus(result.status), result.reason)


class _SubmissionResponse(BaseModel):
    submission_id: str


class _StatusResponse(BaseModel):
    status: AIApprovalStatus
    reason: str | None = None


class HttpAIClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None) -> None:
        self._max_attempts = settings.ai_max_attempts
        self._backoff = settings.ai_retry_backoff_seconds
        self._client = httpx.Client(
            base_url=settings.ai_pipeline_url,
            headers={"Authorization": f"Bearer {settings.ai_pipeline_api_key.get_secret_value()}"},
            timeout=settings.ai_timeout_seconds,
            transport=transport,
        )

    def submit(self, listing: Listing) -> str:
        payload = {
            "listing_id": str(listing.id),
            "food_name": listing.food_name,
            "description": listing.description,
            "image_url": listing.image_url,
            "prepared_at": listing.prepared_at.isoformat(),
            "pickup_deadline": listing.pickup_deadline.isoformat(),
            "total_quantity": listing.total_quantity,
            "location": {
                "latitude": listing.latitude,
                "longitude": listing.longitude,
                "address": listing.pickup_address,
            },
        }
        response = self._request(lambda: self._client.post("/submissions", json=payload))
        return _parse(_SubmissionResponse, response).submission_id

    def get_status(self, submission_id: str) -> AIResult:
        response = self._request(lambda: self._client.get(f"/submissions/{submission_id}"))
        data = _parse(_StatusResponse, response)
        return AIResult(data.status, data.reason)

    def _request(self, send: Callable[[], httpx.Response]) -> httpx.Response:
        problem = ""
        for attempt in range(self._max_attempts):
            if attempt:
                time.sleep(self._backoff * 2 ** (attempt - 1))
            try:
                response = send()
            except httpx.TransportError as error:
                problem = repr(error)
                continue
            if response.is_success:
                return response
            problem = f"HTTP {response.status_code}"
            if response.status_code < 500 and response.status_code != 429:
                raise AIRequestError(problem)
        raise AIUnavailableError(problem)


def _parse[T: BaseModel](model: type[T], response: httpx.Response) -> T:
    try:
        return model.model_validate_json(response.content)
    except ValidationError as error:
        raise AIRequestError("Unexpected response from the AI pipeline") from error


def create_ai_client(settings: Settings) -> AIClient:
    if settings.ai_mock_mode:
        return MockAIClient(settings.ai_mock_result)
    if not settings.ai_pipeline_url:
        raise RuntimeError("AI_PIPELINE_URL is required when AI_MOCK_MODE is false")
    return HttpAIClient(settings)


def create_fallback(settings: Settings) -> TextFallback | None:
    return TextFallback() if settings.ai_fallback_enabled else None


def process_pending_listings(
    db: Session, client: AIClient, fallback: TextFallback | None = None
) -> None:
    """Submit new listings and apply results. When the pipeline fails, the fallback decides.
    Without an approval the listing stays PENDING_AI and the next run asks the pipeline again."""
    pending = select(Listing.id).where(Listing.status == ListingStatus.PENDING_AI)
    listing_ids = db.scalars(pending.order_by(Listing.created_at)).all()
    db.commit()
    available = True
    for listing_id in listing_ids:
        if available:
            try:
                _process_listing(db, client, listing_id)
                continue
            except AIRequestError:
                logger.exception("AI check failed for listing %s", listing_id)
            except AIUnavailableError as error:
                logger.warning("AI pipeline unavailable (%s). Retrying on the next run.", error)
                available = False
        if fallback:
            _run_fallback(db, fallback, listing_id)


def _run_fallback(db: Session, fallback: TextFallback, listing_id: uuid.UUID) -> None:
    try:
        result = fallback.check(db.get_one(Listing, listing_id))
        _apply_result(db, listing_id, result)
        logger.warning("Fallback text check for listing %s: %s", listing_id, result.status)
    except Exception:
        db.rollback()
        logger.exception("Fallback text check failed for listing %s", listing_id)


def _process_listing(db: Session, client: AIClient, listing_id: uuid.UUID) -> None:
    listing = db.get_one(Listing, listing_id)
    # End the transaction, so none stays open during the network calls.
    db.commit()
    if listing.ai_submission_id is None:
        listing.ai_submission_id = client.submit(listing)
        db.commit()
    _apply_result(db, listing_id, client.get_status(listing.ai_submission_id))


def _apply_result(db: Session, listing_id: uuid.UUID, result: AIResult) -> None:
    listing = db.scalars(
        select(Listing)
        .where(Listing.id == listing_id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    ).one()
    if listing.status is ListingStatus.PENDING_AI:
        listing.ai_approval_status = result.status
        if result.status is AIApprovalStatus.APPROVED:
            listing.status = ListingStatus.ACTIVE
            for allocation in listing.allocations:
                allocation.status = AllocationStatus.ACTIVE
            notify_new_food(db, listing)
        elif result.status is AIApprovalStatus.REJECTED:
            listing.status = ListingStatus.AI_REJECTED
            listing.ai_rejection_reason = result.reason
    db.commit()
