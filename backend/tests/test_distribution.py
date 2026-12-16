import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import engine
from app.core.errors import ConflictError
from app.models import DistributionAllocation, Listing, User
from app.models.enums import AllocationType, ListingStatus
from app.services import allocation as inventory
from app.services.transfer import release_by_donor, release_due
from tests.factories import bearer, make_active_listing, make_ngo, make_student

STUDENT, NGO = AllocationType.STUDENT, AllocationType.NGO


def side(db: Session, listing: Listing, channel: AllocationType) -> DistributionAllocation:
    db.refresh(listing, ["allocations"])
    allocation = next(a for a in listing.allocations if a.allocation_type is channel)
    db.refresh(allocation)
    return allocation


def counts(db: Session, listing: Listing, channel: AllocationType) -> tuple[int, int, int, int]:
    """(allocated, available, reserved, collected)"""
    row = side(db, listing, channel)
    return (
        row.allocated_quantity,
        row.available_quantity,
        row.reserved_quantity,
        row.collected_quantity,
    )


def closing_in(minutes: float) -> dict:
    now = datetime.now(UTC)
    return {
        "prepared_at": now - timedelta(hours=5),
        "pickup_deadline": now + timedelta(minutes=minutes),
    }


def run_together(*actions: Callable[[Session], object]) -> list[object]:
    """Run each action in its own thread and transaction, started at the same moment."""
    barrier = threading.Barrier(len(actions))
    results: list[object] = [None] * len(actions)

    def run(index: int, action: Callable[[Session], object]) -> None:
        with Session(engine) as session:
            barrier.wait()
            try:
                action(session)
                session.commit()
                results[index] = "ok"
            except Exception as error:
                session.rollback()
                results[index] = error

    threads = [threading.Thread(target=run, args=item) for item in enumerate(actions)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)
    return results


# --- moving portions ---


def test_portions_move_through_each_state(db: Session) -> None:
    listing = make_active_listing(db, students=10, ngos=5)
    allocation = side(db, listing, STUDENT)
    inventory.reserve(db, allocation.id, 4)
    assert counts(db, listing, STUDENT) == (10, 6, 4, 0)
    inventory.restore(db, allocation.id, 1)
    assert counts(db, listing, STUDENT) == (10, 7, 3, 0)
    inventory.collect(db, allocation.id, 3)
    assert counts(db, listing, STUDENT) == (10, 7, 0, 3)
    assert counts(db, listing, NGO) == (5, 5, 0, 0)


def test_impossible_moves_fail_and_change_nothing(db: Session) -> None:
    listing = make_active_listing(db, students=3, ngos=50)
    allocation = side(db, listing, STUDENT)
    for move in (inventory.reserve, inventory.restore, inventory.collect):
        with pytest.raises(ConflictError):
            move(db, allocation.id, 4)
        with pytest.raises(ValueError):
            move(db, allocation.id, 0)
    assert counts(db, listing, STUDENT) == (3, 3, 0, 0)


def test_closed_allocation_cannot_be_reserved(
    donor_client: TestClient, db: Session, donor: User
) -> None:
    listing = make_active_listing(db, donor_id=donor.id)
    assert donor_client.delete(f"/api/v1/listings/{listing.id}").status_code == 200
    with pytest.raises(ConflictError):
        inventory.reserve(db, side(db, listing, STUDENT).id, 1)


# --- releasing student portions to NGOs ---


def test_donor_release_moves_only_unclaimed_portions(
    donor_client: TestClient, db: Session, donor: User
) -> None:
    listing = make_active_listing(db, students=40, ngos=60, donor_id=donor.id)
    student = side(db, listing, STUDENT)
    inventory.reserve(db, student.id, 7)
    inventory.collect(db, student.id, 2)

    url = f"/api/v1/listings/{listing.id}/release-student-allocation"
    response = donor_client.post(url)
    assert response.status_code == 200
    assert counts(db, listing, STUDENT) == (7, 0, 5, 2)
    assert counts(db, listing, NGO) == (93, 93, 0, 0)
    assert sum(a["allocated_quantity"] for a in response.json()["allocations"]) == 100

    again = donor_client.post(url)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "nothing_to_release"
    assert counts(db, listing, NGO) == (93, 93, 0, 0)


def test_release_works_when_ngos_started_with_nothing(db: Session, donor: User) -> None:
    listing = make_active_listing(db, students=20, ngos=0, donor_id=donor.id)
    release_by_donor(db, donor, listing.id)
    assert counts(db, listing, NGO) == (20, 20, 0, 0)


def test_released_food_moves_between_feeds(client: TestClient, db: Session, donor: User) -> None:
    listing = make_active_listing(db, students=20, ngos=0, donor_id=donor.id)
    student, ngo = make_student(db), make_ngo(db)

    def feed_size(user: User) -> int:
        body = client.get("/api/v1/listings/nearby", headers=bearer(user)).json()
        return len(body["listings"])

    assert (feed_size(student), feed_size(ngo)) == (1, 0)
    release_by_donor(db, donor, listing.id)
    assert (feed_size(student), feed_size(ngo)) == (0, 1)


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": ListingStatus.PENDING_AI},
        {"status": ListingStatus.CANCELLED},
        {"status": ListingStatus.EXPIRED},
        closing_in(-1),
    ],
)
def test_closed_or_expired_listing_cannot_be_released(
    donor_client: TestClient, db: Session, donor: User, overrides: dict
) -> None:
    listing = make_active_listing(db, donor_id=donor.id, **overrides)
    response = donor_client.post(f"/api/v1/listings/{listing.id}/release-student-allocation")
    assert response.status_code == 409
    release_due(db)
    assert counts(db, listing, STUDENT) == (40, 40, 0, 0)
    assert counts(db, listing, NGO) == (60, 60, 0, 0)


def test_only_the_owner_can_release(donor_client: TestClient, db: Session) -> None:
    listing = make_active_listing(db)
    url = f"/api/v1/listings/{listing.id}/release-student-allocation"
    assert donor_client.post(url).status_code == 404
    assert donor_client.post(url, headers=bearer(make_ngo(db))).status_code == 403
    assert counts(db, listing, STUDENT) == (40, 40, 0, 0)


def test_timed_release_waits_for_the_lead_time_and_runs_once(db: Session) -> None:
    due = make_active_listing(db, **closing_in(59))
    early = make_active_listing(db, **closing_in(61))
    release_due(db)
    release_due(db)
    assert counts(db, due, STUDENT) == (0, 0, 0, 0)
    assert counts(db, due, NGO) == (100, 100, 0, 0)
    assert counts(db, early, STUDENT) == (40, 40, 0, 0)


def test_lead_time_comes_from_configuration(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    listing = make_active_listing(db, **closing_in(90))
    monkeypatch.setattr(get_settings(), "release_lead_minutes", 120)
    release_due(db)
    assert counts(db, listing, NGO) == (100, 100, 0, 0)


def test_portions_returned_after_the_release_are_released_too(db: Session) -> None:
    listing = make_active_listing(db, students=10, ngos=0, **closing_in(30))
    student = side(db, listing, STUDENT)
    inventory.reserve(db, student.id, 2)
    release_due(db)
    inventory.restore(db, student.id, 2)
    release_due(db)
    assert counts(db, listing, STUDENT) == (0, 0, 0, 0)
    assert counts(db, listing, NGO) == (10, 10, 0, 0)


def test_donor_lists_only_their_own_allocations(
    donor_client: TestClient, db: Session, donor: User
) -> None:
    mine = make_active_listing(db, donor_id=donor.id)
    make_active_listing(db)
    body = donor_client.get("/api/v1/allocations").json()
    assert [(a["listing_id"], a["allocation_type"]) for a in body] == [
        (str(mine.id), "STUDENT"),
        (str(mine.id), "NGO"),
    ]


# --- simultaneous requests, on real connections ---


def test_last_portions_go_to_exactly_one_of_many(committed_db: Session) -> None:
    listing = make_active_listing(committed_db, students=2, ngos=0)
    allocation_id = side(committed_db, listing, STUDENT).id
    committed_db.commit()
    results = run_together(*[lambda s: inventory.reserve(s, allocation_id, 2)] * 8)
    assert results.count("ok") == 1
    assert all(r == "ok" or isinstance(r, ConflictError) for r in results)
    assert counts(committed_db, listing, STUDENT) == (2, 0, 2, 0)


def test_many_small_reservations_never_oversell(committed_db: Session) -> None:
    listing = make_active_listing(committed_db, students=5, ngos=0)
    allocation_id = side(committed_db, listing, STUDENT).id
    committed_db.commit()
    results = run_together(*[lambda s: inventory.reserve(s, allocation_id, 1)] * 12)
    assert results.count("ok") == 5
    assert counts(committed_db, listing, STUDENT) == (5, 0, 5, 0)


def test_simultaneous_releases_move_portions_once(committed_db: Session) -> None:
    listing = make_active_listing(committed_db, students=40, ngos=60, **closing_in(30))
    committed_db.commit()
    assert run_together(*[release_due] * 6) == ["ok"] * 6
    assert counts(committed_db, listing, STUDENT) == (0, 0, 0, 0)
    assert counts(committed_db, listing, NGO) == (100, 100, 0, 0)


@pytest.mark.parametrize("attempt", range(10))
def test_reservation_racing_a_release_never_duplicates_portions(
    committed_db: Session, attempt: int
) -> None:
    listing = make_active_listing(committed_db, students=3, ngos=0, **closing_in(30))
    allocation_id = side(committed_db, listing, STUDENT).id
    committed_db.commit()
    reserved, released = run_together(lambda s: inventory.reserve(s, allocation_id, 2), release_due)
    assert released == "ok"
    student, ngo = counts(committed_db, listing, STUDENT), counts(committed_db, listing, NGO)
    if reserved == "ok":
        assert (student, ngo) == ((2, 0, 2, 0), (1, 1, 0, 0))
    else:
        assert isinstance(reserved, ConflictError)
        assert (student, ngo) == ((0, 0, 0, 0), (3, 3, 0, 0))
