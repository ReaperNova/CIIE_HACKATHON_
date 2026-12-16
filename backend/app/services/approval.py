"""The only place where a listing is published or refused. Used by the AI job and by admins."""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.errors import ConflictError, NotFoundError
from app.models import Listing, User
from app.models.enums import AIApprovalStatus, AllocationStatus, ListingStatus
from app.services.listing import lock_listing
from app.services.notification import notify_new_food


def apply_decision(
    db: Session, listing: Listing, status: AIApprovalStatus, reason: str | None
) -> None:
    """Record a result for a pending listing. The caller holds the listing lock and commits."""
    if listing.status is not ListingStatus.PENDING_AI:
        return
    listing.ai_approval_status = status
    if status is AIApprovalStatus.APPROVED:
        listing.status = ListingStatus.ACTIVE
        for allocation in listing.allocations:
            allocation.status = AllocationStatus.ACTIVE
        notify_new_food(db, listing)
    elif status is AIApprovalStatus.REJECTED:
        listing.status = ListingStatus.AI_REJECTED
        listing.ai_rejection_reason = reason
    elif status is AIApprovalStatus.NEEDS_REVIEW:
        listing.ai_review_note = reason


def list_for_review(db: Session) -> Sequence[Listing]:
    """Listings that the checks left to a person, most urgent first."""
    return db.scalars(
        select(Listing)
        .where(
            Listing.status == ListingStatus.PENDING_AI,
            Listing.ai_approval_status == AIApprovalStatus.NEEDS_REVIEW,
            Listing.pickup_deadline > datetime.now(UTC),
        )
        .options(
            joinedload(Listing.donor).joinedload(User.donor_profile),
            selectinload(Listing.allocations),
        )
        .order_by(Listing.pickup_deadline)
    ).all()


def review_listing(
    db: Session, listing_id: uuid.UUID, status: AIApprovalStatus, reason: str | None
) -> Listing:
    listing = lock_listing(db, listing_id)
    if listing is None:
        raise NotFoundError("We could not find this donation.")
    if (
        listing.status is not ListingStatus.PENDING_AI
        or listing.ai_approval_status is not AIApprovalStatus.NEEDS_REVIEW
        or listing.pickup_deadline <= datetime.now(UTC)
    ):
        raise ConflictError("This donation is no longer waiting for a review.", "not_in_review")
    apply_decision(db, listing, status, reason)
    db.commit()
    return listing
