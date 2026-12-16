"""Reservations, from the first request to collection.

Every change locks the listing first, so claims, cancellations, releases and expiry on one
listing happen one after another. The claim and its portions are saved together.
"""

import secrets
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.errors import ConflictError, InvalidInputError, NotFoundError
from app.models import Claim, DistributionAllocation, Listing, User
from app.models.enums import (
    AccountStatus,
    AllocationType,
    ClaimStatus,
    ListingStatus,
    UserRole,
    VerificationStatus,
)
from app.services import allocation as inventory
from app.services import notification as notifications
from app.services.discovery import get_visible_listing
from app.services.listing import close_listing, is_open, lock_listing
from app.services.location import get_receiver

# No letters or digits that are easy to confuse when read aloud.
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 6
HISTORY_SIZE = 200

_WITH_DETAILS = (
    joinedload(Claim.listing).joinedload(Listing.donor).joinedload(User.donor_profile),
    joinedload(Claim.claimer).joinedload(User.ngo_profile),
)


@dataclass(frozen=True)
class ClaimLimits:
    """What one receiver can still claim from one listing."""

    quantity: int
    request_open: bool


def get_limits(db: Session, user: User, listing_id: uuid.UUID, available: int) -> ClaimLimits:
    if user.role is UserRole.STUDENT:
        left = get_settings().student_max_per_listing - _claimed_by(db, user, listing_id)
        return ClaimLimits(max(0, min(available, left)), False)
    return ClaimLimits(available, _has_open_request(db, user, listing_id))


def create_claim(db: Session, user: User, listing_id: uuid.UUID, quantity: int) -> Claim:
    """Students reserve at once. NGOs send a request, which holds no portions yet."""
    channel = get_receiver(user).channel
    listing = lock_listing(db, listing_id)
    # Checks the status, deadline, radius and channel. A missing listing fails here too.
    available = get_visible_listing(db, user, listing_id).available_quantity
    assert listing is not None
    allocation_id = db.scalars(
        select(DistributionAllocation.id).where(
            DistributionAllocation.listing_id == listing_id,
            DistributionAllocation.allocation_type == channel,
        )
    ).one()
    claim = Claim(
        listing=listing, allocation_id=allocation_id, claimer_id=user.id, quantity=quantity
    )
    if channel is AllocationType.STUDENT:
        limit = get_settings().student_max_per_listing
        if _claimed_by(db, user, listing_id) + quantity > limit:
            raise ConflictError(
                f"Each student can reserve up to {limit} portions of this food.", "claim_limit"
            )
        _reserve(db, claim)
    else:
        if _has_open_request(db, user, listing_id):
            raise ConflictError(
                "You already have a request waiting for this donor's answer.", "request_open"
            )
        if quantity > available:
            raise ConflictError("There are not enough portions left.", "insufficient_portions")
        claim.status = ClaimStatus.REQUESTED
    db.add(claim)
    db.flush()
    if channel is AllocationType.STUDENT:
        notifications.notify_reserved(db, claim)
    else:
        notifications.notify_requested(db, claim)
    db.commit()
    return claim


def accept_request(db: Session, donor: User, claim_id: uuid.UUID) -> Claim:
    """Reserve the portions for the NGO. If too few are left, the request stays open."""
    claim = _lock_claim(db, claim_id, Listing.donor_id == donor.id)
    _require(claim, ClaimStatus.REQUESTED)
    _require_open(claim)
    ngo = claim.claimer
    if (
        ngo.account_status is not AccountStatus.ACTIVE
        or ngo.ngo_profile is None
        or ngo.ngo_profile.verification_status is not VerificationStatus.VERIFIED
    ):
        raise ConflictError("This organisation is no longer verified.", "ngo_not_verified")
    _reserve(db, claim)
    claim.claimed_at = datetime.now(UTC)
    notifications.notify_request_accepted(db, claim)
    db.commit()
    return claim


def reject_request(db: Session, donor: User, claim_id: uuid.UUID) -> Claim:
    claim = _lock_claim(db, claim_id, Listing.donor_id == donor.id)
    _require(claim, ClaimStatus.REQUESTED)
    claim.status = ClaimStatus.REJECTED
    notifications.notify_request_rejected(db, claim)
    db.commit()
    return claim


def cancel_claim(db: Session, user: User, claim_id: uuid.UUID) -> Claim:
    """Cancel before the deadline, by the receiver or the donor. Portions become available."""
    claim = _lock_claim(db, claim_id, (Claim.claimer_id == user.id) | (Listing.donor_id == user.id))
    by_receiver = claim.claimer_id == user.id
    if by_receiver:
        _require(claim, ClaimStatus.REQUESTED, ClaimStatus.RESERVED)
    else:
        # A donor answers a request with accept or reject.
        _require(claim, ClaimStatus.RESERVED)
    _require_open(claim)
    was_reserved = claim.status is ClaimStatus.RESERVED
    if was_reserved:
        inventory.restore(db, claim.allocation_id, claim.quantity)
    claim.status = ClaimStatus.CANCELLED
    claim.cancelled_by_id = user.id
    if was_reserved:
        notifications.notify_claim_cancelled(db, claim, by_receiver=by_receiver)
    db.commit()
    return claim


def collect_claim(db: Session, donor: User, claim_id: uuid.UUID, code: str | None) -> Claim:
    """Record the handover. A code is optional, but a wrong one stops the collection."""
    claim = _lock_claim(db, claim_id, Listing.donor_id == donor.id)
    _require(claim, ClaimStatus.RESERVED)
    _require_open(claim)
    if code and not secrets.compare_digest(
        code.upper().encode(), (claim.pickup_code or "").encode()
    ):
        raise InvalidInputError(pickup_code="This code does not match the reservation.")
    inventory.collect(db, claim.allocation_id, claim.quantity)
    claim.status = ClaimStatus.COLLECTED
    claim.collected_at = datetime.now(UTC)
    notifications.notify_collected(db, claim)
    _complete_if_empty(db, claim.listing)
    db.commit()
    return claim


def list_my_claims(db: Session, user: User) -> Sequence[Claim]:
    return db.scalars(
        select(Claim)
        .where(Claim.claimer_id == user.id)
        .options(*_WITH_DETAILS)
        .order_by(Claim.created_at.desc(), Claim.id)
        .limit(HISTORY_SIZE)
    ).all()


def list_incoming_claims(db: Session, donor: User) -> Sequence[Claim]:
    """Open claims first, so that the limit never hides one that needs an answer."""
    is_closed = Claim.status.not_in([ClaimStatus.REQUESTED, ClaimStatus.RESERVED])
    return db.scalars(
        select(Claim)
        .join(Claim.listing)
        .where(Listing.donor_id == donor.id)
        .options(*_WITH_DETAILS)
        .order_by(is_closed, Claim.created_at.desc(), Claim.id)
        .limit(HISTORY_SIZE)
    ).all()


def get_party_claim(db: Session, user: User, claim_id: uuid.UUID) -> Claim:
    """A claim that the user made or that is for the user's own donation."""
    claim = db.scalar(
        select(Claim)
        .join(Claim.listing)
        .where(Claim.id == claim_id, (Claim.claimer_id == user.id) | (Listing.donor_id == user.id))
        .options(*_WITH_DETAILS)
    )
    if claim is None:
        raise NotFoundError("We could not find this reservation.")
    return claim


def _lock_claim(db: Session, claim_id: uuid.UUID, allowed) -> Claim:
    """Lock the claim's listing, then read the claim as it is now."""
    listing_id = db.scalar(
        select(Claim.listing_id).join(Claim.listing).where(Claim.id == claim_id, allowed)
    )
    if listing_id is None:
        # The same answer for other people's claims, so ids reveal nothing.
        raise NotFoundError("We could not find this reservation.")
    lock_listing(db, listing_id)
    return db.scalars(
        select(Claim)
        .where(Claim.id == claim_id)
        .options(*_WITH_DETAILS)
        .execution_options(populate_existing=True)
    ).one()


def _reserve(db: Session, claim: Claim) -> None:
    inventory.reserve(db, claim.allocation_id, claim.quantity)
    claim.status = ClaimStatus.RESERVED
    claim.pickup_code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def _require(claim: Claim, *allowed: ClaimStatus) -> None:
    if claim.status not in allowed:
        raise ConflictError(
            "This has already been answered, collected or cancelled.", "invalid_claim_state"
        )


def _require_open(claim: Claim) -> None:
    if not is_open(claim.listing):
        raise ConflictError("The pickup time for this food has passed.", "listing_closed")


def _claimed_by(db: Session, user: User, listing_id: uuid.UUID) -> int:
    """Portions that count towards a student's limit. Cancelled ones do not."""
    statuses = [ClaimStatus.RESERVED, ClaimStatus.COLLECTED]
    total = select(func.coalesce(func.sum(Claim.quantity), 0)).where(
        Claim.listing_id == listing_id, Claim.claimer_id == user.id, Claim.status.in_(statuses)
    )
    return db.scalar(total) or 0


def _has_open_request(db: Session, user: User, listing_id: uuid.UUID) -> bool:
    query = select(Claim.id).where(
        Claim.listing_id == listing_id,
        Claim.claimer_id == user.id,
        Claim.status == ClaimStatus.REQUESTED,
    )
    return db.scalar(query.limit(1)) is not None


def _complete_if_empty(db: Session, listing: Listing) -> None:
    left = db.scalar(
        select(
            func.sum(
                DistributionAllocation.available_quantity + DistributionAllocation.reserved_quantity
            )
        ).where(DistributionAllocation.listing_id == listing.id)
    )
    if left == 0:
        # Requests that nobody answered can no longer be met.
        closed = close_listing(db, listing, ListingStatus.COMPLETED)
        for claim in closed:
            notifications.notify_request_rejected(db, claim)
