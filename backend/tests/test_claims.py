import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError
from app.models import Claim, Listing, Notification, User
from app.models.enums import (
    AccountStatus,
    AllocationStatus,
    AllocationType,
    ClaimStatus,
    ListingStatus,
    NotificationType,
    UserRole,
    VerificationStatus,
)
from app.services import claim as claims
from app.services.expiry import expire_due, remind_due
from app.services.listing import cancel_listing
from app.services.transfer import release_due
from tests.factories import bearer, make_active_listing, make_ngo, make_student, make_user
from tests.inventory import closing_in, counts, run_together

URL = "/api/v1/claims"
STUDENT, NGO = AllocationType.STUDENT, AllocationType.NGO


@pytest.fixture
def listing(db: Session, donor: User) -> Listing:
    return make_active_listing(db, students=10, ngos=50, donor_id=donor.id)


def claim(client: TestClient, user: User, listing: Listing, quantity: int = 1):
    body = {"listing_id": str(listing.id), "quantity": quantity}
    return client.post(URL, json=body, headers=bearer(user))


def act(client: TestClient, user: User, claim_id: str, action: str, **body):
    return client.post(f"{URL}/{claim_id}/{action}", json=body, headers=bearer(user))


def code_of(response) -> str:
    return response.json()["error"]["code"]


def told(db: Session, user: User) -> list[NotificationType]:
    query = select(Notification.notification_type).where(Notification.user_id == user.id)
    return list(db.scalars(query.order_by(Notification.created_at)))


def expire(db: Session, listing: Listing) -> None:
    listing.prepared_at = datetime.now(UTC) - timedelta(hours=5)
    listing.pickup_deadline = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()


# --- students ---


def test_student_reserves_at_once(
    client: TestClient, db: Session, donor: User, listing: Listing
) -> None:
    student = make_student(db, 1)
    response = claim(client, student, listing, 2)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "RESERVED"
    assert len(body["pickup_code"]) == claims.CODE_LENGTH
    assert body["pickup_instructions"] == "Main Canteen, Ground Floor"
    assert body["donor_name"] == "KES College Canteen"
    assert counts(db, listing, STUDENT) == (10, 8, 2, 0)
    assert counts(db, listing, NGO) == (50, 50, 0, 0)
    assert told(db, student) == told(db, donor) == [NotificationType.RESERVATION_CONFIRMED]


def test_student_limit_counts_every_claim_on_the_listing(
    client: TestClient, db: Session, donor: User, listing: Listing
) -> None:
    student = make_student(db)
    assert code_of(claim(client, student, listing, 3)) == "claim_limit"
    first = claim(client, student, listing, 1).json()["id"]
    assert claim(client, student, listing, 1).status_code == 201
    assert code_of(claim(client, student, listing, 1)) == "claim_limit"

    # Collected food still counts. A cancelled reservation does not.
    act(client, donor, first, "collect")
    assert code_of(claim(client, student, listing, 1)) == "claim_limit"
    second = claim(client, make_student(db), listing, 2)
    assert second.status_code == 201

    other = make_active_listing(db)
    mine = claim(client, student, other, 2).json()["id"]
    act(client, student, mine, "cancel")
    assert claim(client, student, other, 2).status_code == 201


def test_student_limit_comes_from_configuration(
    client: TestClient, db: Session, listing: Listing, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "student_max_per_listing", 5)
    assert claim(client, make_student(db), listing, 5).status_code == 201


def test_detail_page_shows_what_is_still_claimable(
    client: TestClient, db: Session, listing: Listing
) -> None:
    student, ngo = make_student(db), make_ngo(db)

    def detail(user: User) -> tuple[int, bool]:
        body = client.get(f"/api/v1/listings/{listing.id}", headers=bearer(user)).json()
        return body["claimable_quantity"], body["request_open"]

    assert (detail(student), detail(ngo)) == ((2, False), (50, False))
    claim(client, student, listing, 1)
    claim(client, ngo, listing, 20)
    assert (detail(student), detail(ngo)) == ((1, False), (50, True))


@pytest.mark.parametrize("quantity", [0, -1, "two", 1.5])
def test_quantity_must_be_a_positive_whole_number(
    client: TestClient, db: Session, listing: Listing, quantity: object
) -> None:
    body = {"listing_id": str(listing.id), "quantity": quantity}
    response = client.post(URL, json=body, headers=bearer(make_student(db)))
    assert response.status_code == 422


def test_more_than_the_portions_left_fails_cleanly(client: TestClient, db: Session) -> None:
    listing = make_active_listing(db, students=1, ngos=5)
    assert code_of(claim(client, make_student(db), listing, 2)) == "insufficient_portions"
    assert code_of(claim(client, make_ngo(db), listing, 6)) == "insufficient_portions"
    assert db.scalars(select(Claim)).all() == []
    assert counts(db, listing, STUDENT) == (1, 1, 0, 0)


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": ListingStatus.PENDING_AI},
        {"status": ListingStatus.CANCELLED},
        {"status": ListingStatus.AI_REJECTED},
        closing_in(-1),
        {"latitude": 20.0},
        {"students": 0},
    ],
)
def test_unavailable_food_cannot_be_reserved(
    client: TestClient, db: Session, overrides: dict
) -> None:
    listing = make_active_listing(db, **overrides)
    assert claim(client, make_student(db), listing).status_code == 404


def test_only_eligible_receivers_can_claim(
    client: TestClient, db: Session, donor: User, listing: Listing
) -> None:
    for user in (
        donor,
        make_user(db, UserRole.ADMIN),
        make_ngo(db, status=VerificationStatus.PENDING),
        make_ngo(db, status=VerificationStatus.REJECTED),
    ):
        assert claim(client, user, listing).status_code == 403
    missing = client.post(
        URL,
        json={"listing_id": str(uuid.uuid4()), "quantity": 1},
        headers=bearer(make_student(db)),
    )
    assert missing.status_code == 404


# --- NGO requests ---


def test_ngo_request_holds_nothing_until_the_donor_accepts(
    client: TestClient, db: Session, donor: User, listing: Listing
) -> None:
    ngo = make_ngo(db)
    body = claim(client, ngo, listing, 30).json()
    assert (body["status"], body["pickup_code"]) == ("REQUESTED", None)
    assert counts(db, listing, NGO) == (50, 50, 0, 0)
    assert told(db, donor) == [NotificationType.NGO_REQUEST_RECEIVED]

    accepted = act(client, donor, body["id"], "accept")
    assert accepted.json()["status"] == "RESERVED"
    assert accepted.json()["claimer_name"] == "Food For All"
    assert counts(db, listing, NGO) == (50, 20, 30, 0)
    assert counts(db, listing, STUDENT) == (10, 10, 0, 0)
    assert told(db, ngo) == [NotificationType.NGO_ALLOCATION_ACCEPTED]
    (mine,) = client.get(f"{URL}/my", headers=bearer(ngo)).json()
    assert mine["pickup_code"]
    assert code_of(act(client, donor, body["id"], "accept")) == "invalid_claim_state"


def test_donor_can_reject_a_request(
    client: TestClient, db: Session, donor: User, listing: Listing
) -> None:
    ngo = make_ngo(db)
    claim_id = claim(client, ngo, listing, 30).json()["id"]
    assert act(client, donor, claim_id, "reject").json()["status"] == "REJECTED"
    assert told(db, ngo) == [NotificationType.NGO_ALLOCATION_REJECTED]
    assert code_of(act(client, donor, claim_id, "accept")) == "invalid_claim_state"
    assert claim(client, ngo, listing, 10).status_code == 201


def test_accepting_too_much_leaves_the_request_open(
    client: TestClient, db: Session, donor: User, listing: Listing
) -> None:
    first, second = make_ngo(db), make_ngo(db)
    one = claim(client, first, listing, 40).json()["id"]
    two = claim(client, second, listing, 40).json()["id"]
    assert act(client, donor, one, "accept").status_code == 200
    assert code_of(act(client, donor, two, "accept")) == "insufficient_portions"
    (mine,) = client.get(f"{URL}/my", headers=bearer(second)).json()
    assert mine["status"] == "REQUESTED"
    assert counts(db, listing, NGO) == (50, 10, 40, 0)
    assert act(client, donor, two, "reject").status_code == 200


def test_one_open_request_per_ngo_and_listing(
    client: TestClient, db: Session, listing: Listing
) -> None:
    ngo = make_ngo(db)
    claim(client, ngo, listing, 5)
    assert code_of(claim(client, ngo, listing, 5)) == "request_open"


@pytest.mark.parametrize("change", ["rejected", "suspended"])
def test_request_of_an_ngo_that_lost_its_status_cannot_be_accepted(
    client: TestClient, db: Session, donor: User, listing: Listing, change: str
) -> None:
    ngo = make_ngo(db)
    claim_id = claim(client, ngo, listing, 5).json()["id"]
    if change == "rejected":
        ngo.ngo_profile.verification_status = VerificationStatus.REJECTED
    else:
        ngo.account_status = AccountStatus.SUSPENDED
    db.commit()
    assert code_of(act(client, donor, claim_id, "accept")) == "ngo_not_verified"
    assert counts(db, listing, NGO) == (50, 50, 0, 0)


# --- collection ---


def test_collection_with_the_pickup_code_works_once(
    client: TestClient, db: Session, donor: User, listing: Listing
) -> None:
    student = make_student(db)
    body = claim(client, student, listing, 2).json()
    wrong = act(client, donor, body["id"], "collect", pickup_code="000000")
    assert wrong.status_code == 422
    assert "pickup_code" in wrong.json()["error"]["fields"]
    assert counts(db, listing, STUDENT) == (10, 8, 2, 0)

    code = f" {body['pickup_code'].lower()} "
    done = act(client, donor, body["id"], "collect", pickup_code=code)
    assert done.json()["status"] == "COLLECTED"
    assert done.json()["collected_at"]
    assert counts(db, listing, STUDENT) == (10, 8, 0, 2)
    assert told(db, student)[-1] is NotificationType.COLLECTION_COMPLETED

    again = act(client, donor, body["id"], "collect", pickup_code=body["pickup_code"])
    assert code_of(again) == "invalid_claim_state"
    assert counts(db, listing, STUDENT) == (10, 8, 0, 2)
    (mine,) = client.get(f"{URL}/my", headers=bearer(student)).json()
    assert mine["pickup_code"] is None


def test_collection_without_a_code_is_allowed(
    client: TestClient, db: Session, donor: User, listing: Listing
) -> None:
    claim_id = claim(client, make_student(db), listing).json()["id"]
    assert act(client, donor, claim_id, "collect").status_code == 200


def test_donor_never_receives_the_code(
    client: TestClient, db: Session, donor: User, listing: Listing
) -> None:
    claim(client, make_student(db), listing)
    (incoming,) = client.get(f"{URL}/incoming", headers=bearer(donor)).json()
    assert "pickup_code" not in incoming


def test_collecting_everything_completes_the_listing(
    client: TestClient, db: Session, donor: User
) -> None:
    listing = make_active_listing(db, students=2, ngos=5, donor_id=donor.id)
    ngo, late = make_ngo(db), make_ngo(db)
    one = claim(client, make_student(db), listing, 2).json()["id"]
    two = claim(client, ngo, listing, 5).json()["id"]
    unanswered = claim(client, late, listing, 1).json()["id"]
    act(client, donor, two, "accept")
    act(client, donor, one, "collect")
    db.refresh(listing)
    assert listing.status is ListingStatus.ACTIVE
    act(client, donor, two, "collect")
    db.refresh(listing)
    assert listing.status is ListingStatus.COMPLETED
    assert counts(db, listing, NGO) == (5, 0, 0, 5)
    assert db.get_one(Claim, uuid.UUID(unanswered)).status is ClaimStatus.CANCELLED
    assert told(db, late) == [NotificationType.NGO_ALLOCATION_REJECTED]


# --- cancellation ---


def test_cancelling_returns_portions_to_the_same_channel(
    client: TestClient, db: Session, donor: User, listing: Listing
) -> None:
    student, ngo = make_student(db), make_ngo(db)
    one = claim(client, student, listing, 2).json()["id"]
    two = claim(client, ngo, listing, 30).json()["id"]
    act(client, donor, two, "accept")

    assert act(client, student, one, "cancel").json()["status"] == "CANCELLED"
    assert counts(db, listing, STUDENT) == (10, 10, 0, 0)
    assert told(db, donor)[-1] is NotificationType.RESERVATION_CANCELLED
    assert act(client, donor, two, "cancel").json()["status"] == "CANCELLED"
    assert counts(db, listing, NGO) == (50, 50, 0, 0)
    assert told(db, ngo)[-1] is NotificationType.RESERVATION_CANCELLED
    assert db.get_one(Claim, uuid.UUID(one)).cancelled_by_id == student.id

    assert code_of(act(client, student, one, "cancel")) == "invalid_claim_state"
    assert counts(db, listing, STUDENT) == (10, 10, 0, 0)


def test_withdrawing_a_request_changes_no_portions(
    client: TestClient, db: Session, donor: User, listing: Listing
) -> None:
    ngo = make_ngo(db)
    claim_id = claim(client, ngo, listing, 30).json()["id"]
    # The donor answers a request with accept or reject.
    assert code_of(act(client, donor, claim_id, "cancel")) == "invalid_claim_state"
    assert act(client, ngo, claim_id, "cancel").status_code == 200
    assert counts(db, listing, NGO) == (50, 50, 0, 0)


def test_collected_food_cannot_be_cancelled(
    client: TestClient, db: Session, donor: User, listing: Listing
) -> None:
    student = make_student(db)
    claim_id = claim(client, student, listing).json()["id"]
    act(client, donor, claim_id, "collect")
    for user in (student, donor):
        assert code_of(act(client, user, claim_id, "cancel")) == "invalid_claim_state"


def test_nothing_can_change_after_the_deadline(
    client: TestClient, db: Session, donor: User, listing: Listing
) -> None:
    student = make_student(db)
    reserved = claim(client, student, listing, 2).json()["id"]
    requested = claim(client, make_ngo(db), listing, 5).json()["id"]
    expire(db, listing)
    assert code_of(act(client, student, reserved, "cancel")) == "listing_closed"
    assert code_of(act(client, donor, reserved, "collect")) == "listing_closed"
    assert code_of(act(client, donor, requested, "accept")) == "listing_closed"
    # Nothing expired may become available again.
    assert counts(db, listing, STUDENT) == (10, 8, 2, 0)


# --- privacy ---


def test_other_people_cannot_touch_or_see_a_claim(
    client: TestClient, db: Session, listing: Listing
) -> None:
    claim_id = claim(client, make_student(db), listing).json()["id"]
    stranger, other_donor = make_student(db), make_user(db)
    assert act(client, stranger, claim_id, "cancel").status_code == 404
    assert client.get(f"{URL}/my", headers=bearer(stranger)).json() == []
    for action in ("accept", "reject", "collect", "cancel"):
        assert act(client, other_donor, claim_id, action).status_code == 404
    assert client.get(f"{URL}/incoming", headers=bearer(other_donor)).json() == []
    for action in ("accept", "reject", "collect"):
        assert act(client, stranger, claim_id, action).status_code == 403


# --- expiry ---


def test_expiry_voids_portions_closes_claims_and_notifies_once(
    client: TestClient, db: Session, donor: User, listing: Listing
) -> None:
    student, eater, ngo = make_student(db), make_student(db), make_ngo(db)
    reserved = claim(client, student, listing, 2).json()["id"]
    eaten = claim(client, eater, listing, 1).json()["id"]
    act(client, donor, eaten, "collect")
    requested = claim(client, ngo, listing, 5).json()["id"]
    expire(db, listing)
    expire_due(db)
    expire_due(db)
    db.refresh(listing)
    assert listing.status is ListingStatus.EXPIRED
    assert {a.status for a in listing.allocations} == {AllocationStatus.CLOSED}
    assert counts(db, listing, STUDENT) == (10, 0, 0, 1)
    assert counts(db, listing, NGO) == (50, 0, 0, 0)
    statuses = [db.get_one(Claim, uuid.UUID(i)).status for i in (reserved, eaten, requested)]
    assert statuses == [ClaimStatus.EXPIRED, ClaimStatus.COLLECTED, ClaimStatus.CANCELLED]
    for user, expected in ((student, 1), (ngo, 1), (donor, 1), (eater, 0)):
        assert told(db, user).count(NotificationType.DONATION_EXPIRED) == expected


def test_expiry_leaves_other_listings_alone(db: Session) -> None:
    fresh = make_active_listing(db)
    waiting = make_active_listing(db, status=ListingStatus.PENDING_AI, **closing_in(-1))
    cancelled = make_active_listing(db, status=ListingStatus.CANCELLED, **closing_in(-1))
    expire_due(db)
    for listing in (fresh, waiting, cancelled):
        db.refresh(listing)
    assert fresh.status is ListingStatus.ACTIVE
    assert waiting.status is ListingStatus.EXPIRED
    assert cancelled.status is ListingStatus.CANCELLED


def test_reminder_is_sent_once_near_the_deadline(
    client: TestClient, db: Session, donor: User
) -> None:
    listing = make_active_listing(db, donor_id=donor.id, **closing_in(45))
    early, late = make_student(db), make_student(db)
    claim(client, early, listing)
    remind_due(db)
    assert NotificationType.PICKUP_REMINDER not in told(db, early)

    listing.pickup_deadline = datetime.now(UTC) + timedelta(minutes=20)
    first = db.scalars(select(Claim)).one()
    first.claimed_at = datetime.now(UTC) - timedelta(minutes=30)
    db.commit()
    claim(client, late, listing)
    # Inside one test every row gets the transaction's start time, so set the real one.
    newest = db.scalars(select(Claim).where(Claim.claimer_id == late.id)).one()
    newest.claimed_at = datetime.now(UTC)
    db.commit()
    remind_due(db)
    remind_due(db)
    assert told(db, early).count(NotificationType.PICKUP_REMINDER) == 1
    assert NotificationType.PICKUP_REMINDER not in told(db, late)


# --- simultaneous requests, on real connections ---


def loaded(session: Session, user: User) -> User:
    return session.get_one(User, user.id)


def test_last_portion_goes_to_exactly_one_student(committed_db: Session) -> None:
    listing = make_active_listing(committed_db, students=1, ngos=0)
    students = [make_student(committed_db) for _ in range(8)]
    committed_db.commit()
    results = run_together(
        *[
            lambda s, u=student: claims.create_claim(s, loaded(s, u), listing.id, 1)
            for student in students
        ]
    )
    assert results.count("ok") == 1
    assert all(r == "ok" or isinstance(r, ConflictError) for r in results)
    assert len(committed_db.scalars(select(Claim)).all()) == 1
    assert counts(committed_db, listing, STUDENT) == (1, 0, 1, 0)


def test_one_student_cannot_beat_the_limit_with_parallel_requests(committed_db: Session) -> None:
    listing = make_active_listing(committed_db, students=10, ngos=0)
    student = make_student(committed_db)
    committed_db.commit()
    results = run_together(
        *[lambda s: claims.create_claim(s, loaded(s, student), listing.id, 1)] * 6
    )
    assert results.count("ok") == 2
    assert counts(committed_db, listing, STUDENT) == (10, 8, 2, 0)


def test_two_acceptances_cannot_share_portions(committed_db: Session) -> None:
    listing = make_active_listing(committed_db, students=0, ngos=10)
    donor = committed_db.get_one(User, listing.donor_id)
    requests = [
        claims.create_claim(committed_db, make_ngo(committed_db), listing.id, 7).id
        for _ in range(2)
    ]
    results = run_together(
        *[
            lambda s, i=claim_id: claims.accept_request(s, loaded(s, donor), i)
            for claim_id in requests
        ]
    )
    assert results.count("ok") == 1
    assert counts(committed_db, listing, NGO) == (10, 3, 7, 0)


def test_collecting_and_cancelling_at_once_happens_once(committed_db: Session) -> None:
    listing = make_active_listing(committed_db, students=5, ngos=0)
    donor, student = committed_db.get_one(User, listing.donor_id), make_student(committed_db)
    claim_id = claims.create_claim(committed_db, student, listing.id, 2).id
    results = run_together(
        lambda s: claims.collect_claim(s, loaded(s, donor), claim_id, None),
        lambda s: claims.cancel_claim(s, loaded(s, student), claim_id),
        lambda s: claims.collect_claim(s, loaded(s, donor), claim_id, None),
    )
    assert results.count("ok") == 1
    assert counts(committed_db, listing, STUDENT) in [(5, 3, 0, 2), (5, 5, 0, 0)]


@pytest.mark.parametrize("attempt", range(5))
def test_everything_at_once_never_loses_or_duplicates_portions(
    committed_db: Session, attempt: int
) -> None:
    """Reservations, a timed release, and a donation cancellation in one moment."""
    listing = make_active_listing(committed_db, students=3, ngos=2, **closing_in(30))
    donor = committed_db.get_one(User, listing.donor_id)
    students = [make_student(committed_db) for _ in range(4)]
    committed_db.commit()
    reserve = [
        lambda s, u=student: claims.create_claim(s, loaded(s, u), listing.id, 1)
        for student in students
    ]
    cancel = [lambda s: cancel_listing(s, loaded(s, donor), listing.id)] if attempt % 2 else []
    results = run_together(*reserve, release_due, *cancel)
    unexpected = [r for r in results if r != "ok" and not hasattr(r, "status_code")]
    assert unexpected == []

    student_side = counts(committed_db, listing, STUDENT)
    ngo_side = counts(committed_db, listing, NGO)
    assert student_side[0] + ngo_side[0] == 5
    reserved = committed_db.scalars(select(Claim).where(Claim.status == ClaimStatus.RESERVED)).all()
    assert sum(item.quantity for item in reserved) == student_side[2]
    if cancel:
        assert student_side[1:] == ngo_side[1:] == (0, 0, 0)
    else:
        assert sum(student_side[1:]) + sum(ngo_side[1:]) == 5
