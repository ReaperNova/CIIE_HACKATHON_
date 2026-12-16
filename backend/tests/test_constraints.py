from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Claim, Notification
from app.models.enums import (
    AIApprovalStatus,
    AllocationType,
    ClaimStatus,
    ListingStatus,
    NotificationType,
    UserRole,
)
from tests.factories import make_allocation, make_listing, make_user


def test_new_listing_starts_pending_ai(db: Session) -> None:
    listing = make_listing(db)
    db.refresh(listing)
    assert listing.status is ListingStatus.PENDING_AI
    assert listing.ai_approval_status is AIApprovalStatus.PENDING


@pytest.mark.parametrize(
    ("quantities", "constraint"),
    [
        ({"available_quantity": -1}, "quantities_not_negative"),
        ({"available_quantity": 0, "reserved_quantity": -1}, "quantities_not_negative"),
        ({"available_quantity": 0, "collected_quantity": -1}, "quantities_not_negative"),
        ({"available_quantity": 41}, "quantities_within_allocated"),
        ({"available_quantity": 39, "reserved_quantity": 2}, "quantities_within_allocated"),
        (
            {"available_quantity": 20, "reserved_quantity": 20, "collected_quantity": 1},
            "quantities_within_allocated",
        ),
    ],
)
def test_impossible_inventory_is_rejected(
    db: Session, quantities: dict[str, int], constraint: str
) -> None:
    listing = make_listing(db)
    with pytest.raises(IntegrityError, match=constraint):
        make_allocation(db, listing, **quantities)


def test_inventory_may_fall_below_allocated_when_portions_are_voided(db: Session) -> None:
    make_allocation(db, make_listing(db), available_quantity=0, collected_quantity=10)


def test_one_allocation_per_channel(db: Session) -> None:
    listing = make_listing(db)
    make_allocation(db, listing)
    make_allocation(db, listing, allocation_type=AllocationType.NGO)
    with pytest.raises(IntegrityError, match="uq_distribution_allocations"):
        make_allocation(db, listing)


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"total_quantity": 0}, "total_quantity_positive"),
        ({"pickup_deadline": datetime(2000, 1, 1, tzinfo=UTC)}, "prepared_before_deadline"),
        ({"latitude": 91.0}, "coordinates_valid"),
        ({"longitude": -181.0}, "coordinates_valid"),
    ],
)
def test_invalid_listing_is_rejected(db: Session, overrides: dict, constraint: str) -> None:
    with pytest.raises(IntegrityError, match=constraint):
        make_listing(db, **overrides)


def test_claim_quantity_must_be_positive(db: Session) -> None:
    listing = make_listing(db)
    allocation = make_allocation(db, listing)
    db.add(
        Claim(
            listing_id=listing.id,
            allocation_id=allocation.id,
            claimer_id=make_user(db, UserRole.STUDENT).id,
            quantity=0,
            status=ClaimStatus.RESERVED,
        )
    )
    with pytest.raises(IntegrityError, match="quantity_positive"):
        db.flush()


def test_email_is_unique(db: Session) -> None:
    make_user(db, email="same@example.com")
    with pytest.raises(IntegrityError, match="uq_users_email"):
        make_user(db, email="same@example.com")


def test_unknown_role_is_rejected_by_the_database(db: Session) -> None:
    with pytest.raises(IntegrityError, match="ck_users_role"):
        db.execute(
            text(
                "INSERT INTO users (name, email, password_hash, role) "
                "VALUES ('x', 'x@example.com', 'x', 'SUPERUSER')"
            )
        )


def test_notifications_are_deduplicated(db: Session) -> None:
    user = make_user(db, UserRole.STUDENT)
    listing = make_listing(db)

    def notify() -> None:
        db.add(
            Notification(
                user_id=user.id,
                listing_id=listing.id,
                notification_type=NotificationType.NEW_FOOD_STUDENT,
                title="New Food Available!",
                message="Paneer Thali",
            )
        )
        db.flush()

    notify()
    with pytest.raises(IntegrityError, match="uq_notifications_dedupe"):
        notify()
