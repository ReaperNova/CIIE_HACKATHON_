"""Closes listings whose pickup deadline has passed, and reminds people before it does."""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models import Claim, Listing
from app.models.enums import ClaimStatus, ListingStatus
from app.services.listing import close_listing, lock_listing
from app.services.notification import notify_expired, notify_pickup_soon

logger = logging.getLogger(__name__)

# Pending listings expire too. Otherwise one that never got an answer would stay open for ever.
OPEN_STATUSES = (ListingStatus.ACTIVE, ListingStatus.PENDING_AI)


def expire_due(db: Session) -> None:
    """Void every uncollected portion of each overdue listing. Expired food never comes back."""
    due = db.scalars(
        select(Listing.id).where(
            Listing.status.in_(OPEN_STATUSES), Listing.pickup_deadline <= datetime.now(UTC)
        )
    ).all()
    db.commit()
    for listing_id in due:
        try:
            listing = lock_listing(db, listing_id)
            if listing and listing.status in OPEN_STATUSES:
                closed = close_listing(
                    db, listing, ListingStatus.EXPIRED, reserved_becomes=ClaimStatus.EXPIRED
                )
                notify_expired(db, listing, {claim.claimer_id for claim in closed})
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("Could not expire listing %s", listing_id)


def remind_due(db: Session) -> None:
    """Remind each receiver once, PICKUP_REMINDER_MINUTES before the deadline."""
    now = datetime.now(UTC)
    lead = timedelta(minutes=get_settings().pickup_reminder_minutes)
    claims = db.scalars(
        select(Claim)
        .join(Claim.listing)
        .where(
            Claim.status == ClaimStatus.RESERVED,
            Listing.status == ListingStatus.ACTIVE,
            Listing.pickup_deadline > now,
            Listing.pickup_deadline <= now + lead,
            # Someone who reserved a moment ago does not need a reminder.
            Claim.claimed_at < Listing.pickup_deadline - lead,
        )
        .options(joinedload(Claim.listing))
    ).all()
    for claim in claims:
        notify_pickup_soon(db, claim)
    db.commit()
