from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Claim, Listing, Notification, User
from app.models.enums import (
    AccountStatus,
    AIApprovalStatus,
    AllocationStatus,
    ClaimStatus,
    ListingStatus,
    NotificationType,
    UserRole,
    VerificationStatus,
)
from app.services import notification as notifications
from app.services.ai_integration import MockAIClient, process_pending_listings
from app.services.transfer import release_by_donor, release_due
from tests.factories import bearer, make_active_listing, make_ngo, make_student, make_user

URL = "/api/v1/notifications"


def pending(db: Session, **overrides) -> Listing:
    listing = make_active_listing(db, status=ListingStatus.PENDING_AI, **overrides)
    for allocation in listing.allocations:
        allocation.status = AllocationStatus.CLOSED
    db.commit()
    return listing


def run_ai(db: Session, result: AIApprovalStatus = AIApprovalStatus.APPROVED) -> None:
    process_pending_listings(db, MockAIClient(result))


def received(db: Session) -> dict:
    """Types received, by user id."""
    result: dict = {}
    for row in db.scalars(select(Notification).order_by(Notification.created_at)):
        result.setdefault(row.user_id, []).append(row.notification_type)
    return result


def test_approval_notifies_only_eligible_receivers(db: Session) -> None:
    student, ngo = make_student(db, 2), make_ngo(db, 8)
    make_student(db, 4)
    make_ngo(db, 11)
    make_ngo(db, status=VerificationStatus.PENDING)
    make_ngo(db, status=VerificationStatus.REJECTED)
    make_student(db).account_status = AccountStatus.SUSPENDED
    make_user(db, UserRole.ADMIN)
    pending(db, students=40, ngos=60)

    run_ai(db)
    assert received(db) == {
        student.id: [NotificationType.NEW_FOOD_STUDENT],
        ngo.id: [NotificationType.NEW_FOOD_NGO],
    }
    messages = {n.user_id: n.message for n in db.scalars(select(Notification))}
    assert messages[student.id].startswith(
        "Paneer Thali · 40 portions · KES College Canteen · Pickup by "
    )
    assert "60 portions" in messages[ngo.id]


@pytest.mark.parametrize(("students", "ngos"), [(50, 0), (0, 50)])
def test_channel_without_portions_is_not_notified(db: Session, students: int, ngos: int) -> None:
    student, ngo = make_student(db), make_ngo(db)
    pending(db, students=students, ngos=ngos)
    run_ai(db)
    assert set(received(db)) == {student.id if students else ngo.id}


def test_radius_comes_from_configuration(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    student = make_student(db, 5)
    pending(db)
    monkeypatch.setattr(get_settings(), "student_radius_km", 6)
    run_ai(db)
    assert set(received(db)) == {student.id}


@pytest.mark.parametrize(
    "result",
    [AIApprovalStatus.REJECTED, AIApprovalStatus.NEEDS_REVIEW, AIApprovalStatus.PENDING],
)
def test_nothing_is_sent_without_approval(db: Session, result: AIApprovalStatus) -> None:
    make_student(db)
    pending(db)
    run_ai(db, result)
    assert received(db) == {}


def test_late_approval_of_expired_food_is_silent(db: Session) -> None:
    make_student(db)
    past = datetime.now(UTC) - timedelta(minutes=1)
    pending(db, prepared_at=past - timedelta(hours=1), pickup_deadline=past)
    run_ai(db)
    assert received(db) == {}


def test_new_food_is_announced_once_per_listing(db: Session) -> None:
    student = make_student(db)
    first, second = make_active_listing(db), make_active_listing(db)
    for listing in (first, first, second):
        notifications.notify_new_food(db, listing)
    assert received(db) == {student.id: [NotificationType.NEW_FOOD_STUDENT] * 2}


def test_release_notifies_ngos_once(db: Session, donor: User) -> None:
    make_student(db)
    ngo = make_ngo(db)
    listing = make_active_listing(db, students=12, ngos=0, donor_id=donor.id)
    release_by_donor(db, donor, listing.id)
    release_due(db)
    assert received(db) == {ngo.id: [NotificationType.STUDENT_ALLOCATION_RELEASED]}
    assert "12 portions" in db.scalars(select(Notification)).one().message


def test_cancelling_a_donation_notifies_each_open_claimer_once(
    donor_client: TestClient, db: Session, donor: User
) -> None:
    listing = make_active_listing(db, donor_id=donor.id)
    waiting, finished = make_student(db, 400), make_student(db, 400)
    for user, status in (
        (waiting, ClaimStatus.RESERVED),
        (waiting, ClaimStatus.RESERVED),
        (finished, ClaimStatus.COLLECTED),
    ):
        db.add(
            Claim(
                listing_id=listing.id,
                allocation_id=listing.allocations[0].id,
                claimer_id=user.id,
                quantity=1,
                status=status,
            )
        )
    db.commit()
    assert donor_client.delete(f"/api/v1/listings/{listing.id}").status_code == 200
    assert received(db) == {waiting.id: [NotificationType.DONATION_CANCELLED]}


def add(db: Session, user: User, listing: Listing, title: str = "Hi") -> Notification:
    item = Notification(
        user_id=user.id,
        listing_id=listing.id,
        notification_type=NotificationType.RESERVATION_CANCELLED,
        title=title,
        message="x",
    )
    db.add(item)
    db.commit()
    return item


def test_claim_events_can_repeat(db: Session, donor: User) -> None:
    listing = make_active_listing(db, donor_id=donor.id)
    add(db, donor, listing)
    add(db, donor, listing)
    assert len(received(db)[donor.id]) == 2


def test_feed_and_read_state_are_private(client: TestClient, db: Session) -> None:
    listing = make_active_listing(db)
    me, other = make_student(db), make_student(db)
    mine, _ = add(db, me, listing), add(db, me, listing)
    theirs = add(db, other, listing)

    def feed(user: User) -> dict:
        return client.get(URL, headers=bearer(user)).json()

    assert (feed(me)["unread_count"], len(feed(me)["notifications"])) == (2, 2)
    assert feed(me)["poll_seconds"] == 30

    assert client.patch(f"{URL}/{mine.id}/read", headers=bearer(me)).status_code == 204
    assert feed(me)["unread_count"] == 1
    assert client.patch(f"{URL}/{theirs.id}/read", headers=bearer(me)).status_code == 404
    assert client.patch(f"{URL}/read-all", headers=bearer(me)).status_code == 204
    assert feed(me)["unread_count"] == 0
    assert feed(other)["unread_count"] == 1
    assert client.get(URL).status_code == 401


def test_deadline_is_shown_in_india_time() -> None:
    today = datetime.now(notifications.INDIA)
    assert notifications.format_deadline(today.replace(hour=16, minute=0)) == "4 PM"
    assert notifications.format_deadline(today.replace(hour=0, minute=5)) == "12:05 AM"
    other_day = datetime(2031, 3, 1, 20, 0, tzinfo=UTC)
    assert notifications.format_deadline(other_day) == "2 Mar, 1:30 AM"
