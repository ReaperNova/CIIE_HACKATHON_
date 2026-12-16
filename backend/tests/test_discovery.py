import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import DistributionAllocation, Listing, User
from app.models.enums import AllocationStatus, AllocationType, ListingStatus, VerificationStatus
from tests.factories import (
    KM,
    LATITUDE,
    LONGITUDE,
    bearer,
    make_active_listing,
    make_ngo,
    make_student,
    make_user,
)

URL = "/api/v1/listings"


def nearby(client: TestClient, user: User) -> list[dict]:
    response = client.get(f"{URL}/nearby", headers=bearer(user))
    assert response.status_code == 200, response.text
    return response.json()["listings"]


def allocation(listing: Listing, channel: AllocationType) -> DistributionAllocation:
    return next(a for a in listing.allocations if a.allocation_type is channel)


def test_student_and_ngo_each_see_only_their_own_portions(client: TestClient, db: Session) -> None:
    listing = make_active_listing(db, students=40, ngos=60)
    for user, portions in ((make_student(db), 40), (make_ngo(db), 60)):
        (item,) = nearby(client, user)
        assert item["id"] == str(listing.id)
        assert item["available_quantity"] == portions
        assert item["donor_name"] == "KES College Canteen"
        assert "allocations" not in item and "total_quantity" not in item


@pytest.mark.parametrize(("students", "ngos"), [(0, 50), (50, 0)])
def test_channel_without_portions_sees_nothing(
    client: TestClient, db: Session, students: int, ngos: int
) -> None:
    listing = make_active_listing(db, students=students, ngos=ngos)
    for user, portions in ((make_student(db), students), (make_ngo(db), ngos)):
        assert len(nearby(client, user)) == (1 if portions else 0)
        detail = client.get(f"{URL}/{listing.id}", headers=bearer(user))
        assert detail.status_code == (200 if portions else 404)


@pytest.mark.parametrize(
    ("make_receiver", "inside", "outside"), [(make_student, 2.9, 3.1), (make_ngo, 9.9, 10.1)]
)
def test_default_radius_per_role(
    client: TestClient, db: Session, make_receiver, inside: float, outside: float
) -> None:
    listing = make_active_listing(db)
    near, far = make_receiver(db, inside), make_receiver(db, outside)
    assert [item["distance_km"] for item in nearby(client, near)] == [inside]
    assert nearby(client, far) == []
    assert client.get(f"{URL}/{listing.id}", headers=bearer(far)).status_code == 404


def test_radius_comes_from_configuration(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    make_active_listing(db)
    student = make_student(db, 5)
    assert nearby(client, student) == []
    monkeypatch.setattr(get_settings(), "student_radius_km", 6)
    assert len(nearby(client, student)) == 1
    body = client.get(f"{URL}/nearby", headers=bearer(student)).json()
    assert body["radius_km"] == 6


def test_distance_accounts_for_longitude(client: TestClient, db: Session) -> None:
    # At this latitude 0.02 degrees of longitude is about 2.1 km, not 2.2 km.
    make_active_listing(db, longitude=LONGITUDE + 0.02)
    assert nearby(client, make_student(db))[0]["distance_km"] == 2.1


def test_nearest_food_comes_first(client: TestClient, db: Session) -> None:
    for km in (2, 0.5, 1):
        make_active_listing(db, latitude=LATITUDE + km * KM)
    assert [item["distance_km"] for item in nearby(client, make_student(db))] == [0.5, 1.0, 2.0]


@pytest.mark.parametrize(
    "status", [status for status in ListingStatus if status is not ListingStatus.ACTIVE]
)
def test_only_active_listings_are_visible(
    client: TestClient, db: Session, status: ListingStatus
) -> None:
    listing = make_active_listing(db, status=status)
    student = make_student(db)
    assert nearby(client, student) == []
    assert client.get(f"{URL}/{listing.id}", headers=bearer(student)).status_code == 404


def test_expired_food_is_hidden_before_the_sweep_runs(client: TestClient, db: Session) -> None:
    past = datetime.now(UTC) - timedelta(minutes=1)
    listing = make_active_listing(db, prepared_at=past - timedelta(hours=2), pickup_deadline=past)
    student = make_student(db)
    assert nearby(client, student) == []
    assert client.get(f"{URL}/{listing.id}", headers=bearer(student)).status_code == 404


def test_closed_allocation_is_hidden(client: TestClient, db: Session) -> None:
    listing = make_active_listing(db)
    allocation(listing, AllocationType.STUDENT).status = AllocationStatus.CLOSED
    db.commit()
    assert nearby(client, make_student(db)) == []
    assert len(nearby(client, make_ngo(db))) == 1


def test_fully_claimed_food_leaves_the_feed_but_its_page_still_opens(
    client: TestClient, db: Session
) -> None:
    listing = make_active_listing(db)
    students = allocation(listing, AllocationType.STUDENT)
    students.available_quantity, students.reserved_quantity = 0, 40
    db.commit()
    student = make_student(db)
    assert nearby(client, student) == []
    detail = client.get(f"{URL}/{listing.id}", headers=bearer(student))
    assert detail.status_code == 200
    assert detail.json()["available_quantity"] == 0
    assert detail.json()["pickup_instructions"] == "Main Canteen, Ground Floor"


@pytest.mark.parametrize("status", [VerificationStatus.PENDING, VerificationStatus.REJECTED])
def test_unverified_ngo_sees_nothing(
    client: TestClient, db: Session, status: VerificationStatus
) -> None:
    listing = make_active_listing(db)
    headers = bearer(make_ngo(db, status=status))
    for url in (f"{URL}/nearby", f"{URL}/{listing.id}"):
        response = client.get(url, headers=headers)
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "ngo_not_verified"


def test_donors_have_no_nearby_feed(donor_client: TestClient) -> None:
    assert donor_client.get(f"{URL}/nearby").status_code == 403


def test_receivers_cannot_use_donor_actions(client: TestClient, db: Session) -> None:
    url = f"{URL}/{make_active_listing(db).id}"
    headers = bearer(make_student(db))
    assert client.get(URL, headers=headers).status_code == 403
    assert client.delete(url, headers=headers).status_code == 403
    body = {"pickup_instructions": "x"}
    assert client.patch(url, json=body, headers=headers).status_code == 403


@pytest.mark.parametrize("make_receiver", [make_student, make_ngo])
def test_moving_changes_what_is_nearby(client: TestClient, db: Session, make_receiver) -> None:
    make_active_listing(db)
    user = make_receiver(db, 500)
    assert nearby(client, user) == []
    place = {"latitude": LATITUDE, "longitude": LONGITUDE, "address": "New hostel"}
    response = client.put("/api/v1/location", json=place, headers=bearer(user))
    assert response.status_code == 200
    profile = response.json()["student_profile"] or response.json()["ngo_profile"]
    assert profile["address"] == "New hostel"
    assert len(nearby(client, user)) == 1


def test_location_rules(client: TestClient, db: Session, donor: User) -> None:
    place = {"latitude": 95, "longitude": 0, "address": "x"}
    headers = bearer(make_student(db))
    assert client.put("/api/v1/location", json=place, headers=headers).status_code == 422
    place["latitude"] = 10
    assert client.put("/api/v1/location", json=place, headers=bearer(donor)).status_code == 403


def test_unknown_listing_is_not_found(client: TestClient, db: Session) -> None:
    url = f"{URL}/{uuid.uuid4()}"
    for user in (make_student(db), make_ngo(db), make_user(db)):
        assert client.get(url, headers=bearer(user)).status_code == 404
