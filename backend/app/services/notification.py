"""In-app notifications. The notify functions only add rows. They run inside the caller's
transaction, so a notification is saved if, and only if, the event behind it is."""

import uuid
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.models import DonorProfile, Listing, Notification, User
from app.models.enums import AllocationType, NotificationType
from app.schemas.notification import NotificationFeed, NotificationOut
from app.services.location import find_receivers

INDIA = ZoneInfo("Asia/Kolkata")
FEED_SIZE = 50


def notify_new_food(db: Session, listing: Listing) -> None:
    """Tell eligible receivers about a newly approved listing, for each channel with portions."""
    for allocation in listing.allocations:
        if allocation.allocated_quantity == 0:
            continue
        if allocation.allocation_type is AllocationType.STUDENT:
            kind, title = NotificationType.NEW_FOOD_STUDENT, "New Food Available!"
        else:
            kind, title = NotificationType.NEW_FOOD_NGO, "New Bulk Food Donation Available!"
        _notify_receivers(
            db, listing, allocation.allocation_type, allocation.allocated_quantity, kind, title
        )


def notify_released(db: Session, listing: Listing, portions: int) -> None:
    """Tell eligible NGOs that unclaimed student portions are now theirs to request."""
    _notify_receivers(
        db,
        listing,
        AllocationType.NGO,
        portions,
        NotificationType.STUDENT_ALLOCATION_RELEASED,
        "More Bulk Food Available!",
    )


def notify_donation_cancelled(
    db: Session, listing: Listing, claimer_ids: Iterable[uuid.UUID]
) -> None:
    _add(
        db,
        claimer_ids,
        listing,
        NotificationType.DONATION_CANCELLED,
        "Donation cancelled",
        f"The donor cancelled {listing.food_name}. Please do not travel to collect it.",
    )


def get_feed(db: Session, user: User) -> NotificationFeed:
    """The newest notifications, with the unread total and how often to ask again."""
    mine = Notification.user_id == user.id
    unread = db.scalar(select(func.count()).where(mine, Notification.is_read.is_(False)))
    latest: Sequence[Notification] = db.scalars(
        select(Notification)
        .where(mine)
        .order_by(Notification.created_at.desc(), Notification.id)
        .limit(FEED_SIZE)
    ).all()
    return NotificationFeed(
        unread_count=unread or 0,
        poll_seconds=get_settings().notification_poll_seconds,
        notifications=[NotificationOut.model_validate(item) for item in latest],
    )


def mark_read(db: Session, user: User, notification_id: uuid.UUID) -> None:
    updated = db.scalar(
        update(Notification)
        .where(Notification.id == notification_id, Notification.user_id == user.id)
        .values(is_read=True)
        .returning(Notification.id)
    )
    if updated is None:
        raise NotFoundError("We could not find this notification.")
    db.commit()


def mark_all_read(db: Session, user: User) -> None:
    db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()


def format_deadline(deadline: datetime) -> str:
    """'4 PM' or '4:30 PM' in India time, with the date when it is not today."""
    local = deadline.astimezone(INDIA)
    hour = local.hour % 12 or 12
    minutes = f":{local.minute:02}" if local.minute else ""
    time = f"{hour}{minutes} {'AM' if local.hour < 12 else 'PM'}"
    if local.date() == datetime.now(INDIA).date():
        return time
    return f"{local.day} {local:%b}, {time}"


def _notify_receivers(
    db: Session,
    listing: Listing,
    channel: AllocationType,
    portions: int,
    kind: NotificationType,
    title: str,
) -> None:
    if listing.pickup_deadline <= datetime.now(UTC):
        return
    donor_name = db.scalar(
        select(DonorProfile.organisation_name).where(DonorProfile.user_id == listing.donor_id)
    )
    message = " · ".join(
        [
            listing.food_name,
            f"{portions} {'portion' if portions == 1 else 'portions'}",
            donor_name or "",
            f"Pickup by {format_deadline(listing.pickup_deadline)}",
        ]
    )
    receivers = find_receivers(db, channel, listing.latitude, listing.longitude)
    _add(db, receivers, listing, kind, title, message)


def _add(
    db: Session,
    user_ids: Iterable[uuid.UUID],
    listing: Listing,
    kind: NotificationType,
    title: str,
    message: str,
) -> None:
    rows = [
        {
            "user_id": user_id,
            "listing_id": listing.id,
            "notification_type": kind,
            "title": title,
            "message": message,
        }
        for user_id in user_ids
    ]
    if rows:
        # The partial unique index drops repeats, except for types that describe one claim.
        db.execute(insert(Notification).on_conflict_do_nothing(), rows)
