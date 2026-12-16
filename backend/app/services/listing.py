import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.core.errors import ConflictError, InvalidInputError, NotFoundError
from app.models import Claim, DistributionAllocation, Listing, User
from app.models.enums import AllocationStatus, AllocationType, ClaimStatus, ListingStatus
from app.schemas.listing import ListingCreate
from app.services.notification import notify_donation_cancelled
from app.services.storage import ImageStorage, validate_image


def create_listing(
    db: Session, donor: User, data: ListingCreate, photo: bytes, storage: ImageStorage
) -> Listing:
    """Store the donation as PENDING_AI. The AI job picks it up from there."""
    _check_split(data)
    _check_times(data)
    content_type = validate_image(photo)

    # Allocations stay CLOSED until approval, so nothing can be claimed before then.
    # Both channels always get a row, because unclaimed student portions may move to NGOs.
    allocations = [
        DistributionAllocation(
            allocation_type=allocation_type,
            allocated_quantity=quantity,
            available_quantity=quantity,
            status=AllocationStatus.CLOSED,
        )
        for allocation_type, quantity in (
            (AllocationType.STUDENT, data.student_quantity),
            (AllocationType.NGO, data.ngo_quantity),
        )
    ]
    details = data.model_dump(exclude={"photo", "student_quantity", "ngo_quantity", "description"})
    image_url = storage.upload(photo, content_type)
    try:
        listing = Listing(
            **details,
            description=(data.description or "").strip() or None,
            donor_id=donor.id,
            image_url=image_url,
            allocations=allocations,
        )
        db.add(listing)
        db.commit()
    except Exception:
        db.rollback()
        storage.delete(image_url)
        raise
    return listing


def list_donor_listings(db: Session, donor: User) -> Sequence[Listing]:
    return db.scalars(
        select(Listing)
        .where(Listing.donor_id == donor.id)
        .options(selectinload(Listing.allocations))
        .order_by(Listing.created_at.desc())
    ).all()


def get_donor_listing(
    db: Session, donor: User, listing_id: uuid.UUID, *, lock: bool = False
) -> Listing:
    query = select(Listing).where(Listing.id == listing_id, Listing.donor_id == donor.id)
    if lock:
        query = query.with_for_update(key_share=True).execution_options(populate_existing=True)
    listing = db.scalar(query)
    if listing is None:
        # The same answer for another donor's listing, so ids reveal nothing.
        raise NotFoundError("We could not find this donation.")
    return listing


def update_pickup_instructions(
    db: Session, donor: User, listing_id: uuid.UUID, instructions: str
) -> Listing:
    listing = get_donor_listing(db, donor, listing_id, lock=True)
    if listing.status not in (ListingStatus.PENDING_AI, ListingStatus.ACTIVE):
        raise ConflictError("This donation has ended, so it cannot be changed.", "listing_closed")
    listing.pickup_instructions = instructions
    db.commit()
    return listing


def cancel_listing(db: Session, donor: User, listing_id: uuid.UUID) -> Listing:
    """Cancel the donation, void every uncollected portion and cancel its open claims."""
    listing = get_donor_listing(db, donor, listing_id, lock=True)
    if listing.status is not ListingStatus.ACTIVE:
        raise ConflictError("Only an active donation can be cancelled.", "listing_not_active")
    closed = close_listing(db, listing, ListingStatus.CANCELLED)
    notify_donation_cancelled(db, listing, {claim.claimer_id for claim in closed})
    db.commit()
    return listing


def lock_listing(db: Session, listing_id: uuid.UUID) -> Listing | None:
    """Read the listing as it is now and hold it until the transaction ends."""
    return db.scalar(
        select(Listing)
        .where(Listing.id == listing_id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )


def is_open(listing: Listing) -> bool:
    return listing.status is ListingStatus.ACTIVE and listing.pickup_deadline > datetime.now(UTC)


def close_listing(
    db: Session,
    listing: Listing,
    status: ListingStatus,
    *,
    reserved_becomes: ClaimStatus = ClaimStatus.CANCELLED,
) -> Sequence[Claim]:
    """End a listing: void its uncollected portions and return the claims this closed.

    Unanswered requests become CANCELLED. The caller holds the listing lock and commits.
    """
    listing.status = status
    db.execute(
        update(DistributionAllocation)
        .where(DistributionAllocation.listing_id == listing.id)
        .values(available_quantity=0, reserved_quantity=0, status=AllocationStatus.CLOSED)
    )
    claims = db.scalars(
        select(Claim)
        .where(
            Claim.listing_id == listing.id,
            Claim.status.in_([ClaimStatus.REQUESTED, ClaimStatus.RESERVED]),
        )
        .execution_options(populate_existing=True)
    ).all()
    for claim in claims:
        was_reserved = claim.status is ClaimStatus.RESERVED
        claim.status = reserved_becomes if was_reserved else ClaimStatus.CANCELLED
    return claims


def _check_split(data: ListingCreate) -> None:
    if data.student_quantity + data.ngo_quantity != data.total_quantity:
        raise InvalidInputError(
            student_quantity="Student and NGO portions must add up to the total."
        )


def _check_times(data: ListingCreate) -> None:
    if data.pickup_deadline <= datetime.now(UTC):
        raise InvalidInputError(pickup_deadline="The pickup deadline must be in the future.")
    if data.prepared_at >= data.pickup_deadline:
        raise InvalidInputError(prepared_at="Prepared time must be before the pickup deadline.")
