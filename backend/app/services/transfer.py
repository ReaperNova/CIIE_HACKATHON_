"""Moves unclaimed student portions to the NGO side of the same listing."""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError
from app.models import DistributionAllocation, Listing, User
from app.models.enums import AllocationType, ListingStatus
from app.services.listing import get_donor_listing
from app.services.notification import notify_released

logger = logging.getLogger(__name__)


def release_by_donor(db: Session, donor: User, listing_id: uuid.UUID) -> Listing:
    listing = get_donor_listing(db, donor, listing_id, lock=True)
    if not _is_open(listing):
        raise ConflictError("Only an active donation can be released.", "listing_not_active")
    if _transfer(db, listing) == 0:
        raise ConflictError("There are no unclaimed student portions.", "nothing_to_release")
    db.commit()
    return listing


def release_due(db: Session) -> None:
    """Release every listing that has reached pickup_deadline - RELEASE_LEAD_MINUTES."""
    now = datetime.now(UTC)
    lead = timedelta(minutes=get_settings().release_lead_minutes)
    due = db.scalars(
        select(Listing.id)
        .join(DistributionAllocation)
        .where(
            Listing.status == ListingStatus.ACTIVE,
            Listing.pickup_deadline > now,
            Listing.pickup_deadline <= now + lead,
            DistributionAllocation.allocation_type == AllocationType.STUDENT,
            DistributionAllocation.available_quantity > 0,
        )
    ).all()
    db.commit()
    for listing_id in due:
        try:
            listing = db.scalars(
                select(Listing)
                .where(Listing.id == listing_id)
                .with_for_update(key_share=True)
                .execution_options(populate_existing=True)
            ).one()
            # The donor may have cancelled it, or the deadline passed, since the query above.
            if _is_open(listing):
                _transfer(db, listing)
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("Could not release listing %s", listing_id)


def _is_open(listing: Listing) -> bool:
    return listing.status is ListingStatus.ACTIVE and listing.pickup_deadline > datetime.now(UTC)


def _transfer(db: Session, listing: Listing) -> int:
    """Move the available student portions. The caller holds the listing lock and commits.

    Reserved and collected portions stay where they are, and the two allocated quantities
    always add up to the same total.
    """
    allocations = db.scalars(
        select(DistributionAllocation)
        .where(DistributionAllocation.listing_id == listing.id)
        .order_by(DistributionAllocation.id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )
    by_type = {allocation.allocation_type: allocation for allocation in allocations}
    student, ngo = by_type[AllocationType.STUDENT], by_type[AllocationType.NGO]
    portions = student.available_quantity
    student.available_quantity -= portions
    student.allocated_quantity -= portions
    ngo.available_quantity += portions
    ngo.allocated_quantity += portions
    if portions:
        notify_released(db, listing, portions)
    return portions
