import io
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.main import app
from app.models import Claim, Listing, User
from app.models.enums import AllocationStatus, ClaimStatus, ListingStatus, UserRole
from app.services import listing as listing_service
from app.services.storage import get_storage
from tests.factories import FakeStorage, bearer, make_allocation, make_listing, make_user

URL = "/api/v1/listings"


def photo(image_format: str = "JPEG") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), "orange").save(buffer, image_format)
    return buffer.getvalue()


def form(**overrides) -> dict:
    now = datetime.now(UTC)
    values = {
        "food_name": "Paneer Thali",
        "description": "Rice, dal and paneer",
        "total_quantity": 100,
        "student_quantity": 40,
        "ngo_quantity": 60,
        "prepared_at": (now - timedelta(hours=1)).isoformat(),
        "pickup_deadline": (now + timedelta(hours=3)).isoformat(),
        "pickup_address": "KES College, Mumbai",
        "pickup_instructions": "Main Canteen, Ground Floor",
        "latitude": 19.2,
        "longitude": 72.85,
    }
    return values | overrides


def post(client: TestClient, content: bytes | None = None, **overrides):
    files = {"photo": ("food.jpg", content if content is not None else photo(), "image/jpeg")}
    return client.post(URL, data=form(**overrides), files=files)


def listing_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Listing))


def test_donation_is_stored_pending_and_closed_to_claims(
    donor_client: TestClient, db: Session, donor: User, storage: FakeStorage
) -> None:
    response = post(donor_client)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "PENDING_AI"
    assert body["image_url"] in storage.photos
    quantities = {a["allocation_type"]: a["available_quantity"] for a in body["allocations"]}
    assert quantities == {"STUDENT": 40, "NGO": 60}
    assert {a["status"] for a in body["allocations"]} == {"CLOSED"}
    assert db.scalars(select(Listing)).one().donor_id == donor.id


@pytest.mark.parametrize(("student", "ngo"), [(100, 0), (0, 100)])
def test_either_side_of_the_split_may_be_zero(
    donor_client: TestClient, student: int, ngo: int
) -> None:
    response = post(donor_client, student_quantity=student, ngo_quantity=ngo)
    assert response.status_code == 201
    assert len(response.json()["allocations"]) == 2


def _hours(hours: float) -> str:
    return (datetime.now(UTC) + timedelta(hours=hours)).isoformat()


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"student_quantity": 41}, "student_quantity"),
        ({"student_quantity": 39}, "student_quantity"),
        ({"student_quantity": -10, "ngo_quantity": 110}, "student_quantity"),
        ({"total_quantity": 0, "student_quantity": 0, "ngo_quantity": 0}, "total_quantity"),
        ({"pickup_deadline": _hours(-0.5)}, "pickup_deadline"),
        ({"prepared_at": _hours(5)}, "prepared_at"),
        ({"pickup_deadline": "2030-01-01T10:00:00"}, "pickup_deadline"),
        ({"food_name": "  "}, "food_name"),
        ({"latitude": 91}, "latitude"),
        ({"status": "ACTIVE"}, "status"),
    ],
)
def test_invalid_donation_names_the_field_and_stores_nothing(
    donor_client: TestClient, db: Session, storage: FakeStorage, overrides: dict, field: str
) -> None:
    response = post(donor_client, **overrides)
    assert response.status_code == 422
    assert field in response.json()["error"]["fields"]
    assert listing_count(db) == 0
    assert storage.photos == {}


@pytest.mark.parametrize("image_format", ["JPEG", "PNG", "WEBP"])
def test_supported_photo_types(donor_client: TestClient, image_format: str) -> None:
    assert post(donor_client, photo(image_format)).status_code == 201


@pytest.mark.parametrize(
    "content",
    [b"", b"not an image", b"<svg xmlns='http://www.w3.org/2000/svg'/>", photo("GIF")],
)
def test_other_files_are_rejected_whatever_type_they_claim(
    donor_client: TestClient, db: Session, storage: FakeStorage, content: bytes
) -> None:
    response = post(donor_client, content)
    assert response.status_code == 422
    assert "photo" in response.json()["error"]["fields"]
    assert listing_count(db) == 0
    assert storage.photos == {}


def test_photo_size_limit(donor_client: TestClient, storage: FakeStorage) -> None:
    limit = 5 * 1024 * 1024
    # JPEG readers ignore bytes after the end marker, so padding keeps the photo valid.
    assert post(donor_client, photo().ljust(limit, b"\0")).status_code == 201
    response = post(donor_client, photo().ljust(limit + 1, b"\0"))
    assert response.status_code == 422
    assert "5 MB" in response.json()["error"]["fields"]["photo"]
    assert len(storage.photos) == 1


def test_photo_is_removed_when_saving_fails(
    donor_client: TestClient,
    db: Session,
    storage: FakeStorage,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail() -> None:
        raise RuntimeError("database went away")

    monkeypatch.setattr(db, "commit", fail)
    with pytest.raises(RuntimeError):
        post(donor_client)
    assert storage.photos == {}


def test_missing_storage_settings_give_a_clear_error(
    donor_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "supabase_url", "")
    del app.dependency_overrides[get_storage]
    response = post(donor_client)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "photo_storage_not_configured"


@pytest.mark.parametrize("role", [UserRole.STUDENT, UserRole.NGO, UserRole.ADMIN])
def test_only_donors_can_donate(client: TestClient, db: Session, role: UserRole) -> None:
    client.headers.update(bearer(make_user(db, role)))
    assert post(client).status_code == 403
    assert listing_count(db) == 0


def test_donating_requires_login(client: TestClient) -> None:
    assert post(client).status_code == 401


def test_donor_sees_and_changes_only_their_own_listings(
    donor_client: TestClient, db: Session, donor: User
) -> None:
    mine = make_listing(db, donor_id=donor.id, status=ListingStatus.ACTIVE)
    other = make_listing(db, status=ListingStatus.ACTIVE)
    assert [item["id"] for item in donor_client.get(URL).json()] == [str(mine.id)]
    assert donor_client.get(f"{URL}/{mine.id}").status_code == 200
    for listing_id in (other.id, uuid.uuid4()):
        url = f"{URL}/{listing_id}"
        assert donor_client.get(url).status_code == 404
        assert donor_client.patch(url, json={"pickup_instructions": "x"}).status_code == 404
        assert donor_client.delete(url).status_code == 404
    db.refresh(other)
    assert other.status is ListingStatus.ACTIVE


def test_only_pickup_instructions_can_be_edited(
    donor_client: TestClient, db: Session, donor: User
) -> None:
    url = f"{URL}/{make_listing(db, donor_id=donor.id).id}"
    response = donor_client.patch(url, json={"pickup_instructions": "Gate 2"})
    assert response.json()["pickup_instructions"] == "Gate 2"
    sneaky = {"pickup_instructions": "Gate 2", "food_name": "Something else"}
    assert donor_client.patch(url, json=sneaky).status_code == 422


def test_cancelling_voids_inventory_and_open_claims(
    donor_client: TestClient, db: Session, donor: User
) -> None:
    listing = make_listing(db, donor_id=donor.id, status=ListingStatus.ACTIVE)
    allocation = make_allocation(
        db, listing, available_quantity=30, reserved_quantity=6, collected_quantity=4
    )
    claims = {
        status: Claim(
            listing_id=listing.id,
            allocation_id=allocation.id,
            claimer_id=make_user(db, UserRole.STUDENT).id,
            quantity=2,
            status=status,
        )
        for status in (ClaimStatus.REQUESTED, ClaimStatus.RESERVED, ClaimStatus.COLLECTED)
    }
    db.add_all(claims.values())
    db.commit()

    response = donor_client.delete(f"{URL}/{listing.id}")
    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"
    db.expire_all()
    assert (allocation.available_quantity, allocation.reserved_quantity) == (0, 0)
    assert allocation.collected_quantity == 4
    assert allocation.status is AllocationStatus.CLOSED
    assert claims[ClaimStatus.REQUESTED].status is ClaimStatus.CANCELLED
    assert claims[ClaimStatus.RESERVED].status is ClaimStatus.CANCELLED
    assert claims[ClaimStatus.COLLECTED].status is ClaimStatus.COLLECTED


@pytest.mark.parametrize(
    "status", [status for status in ListingStatus if status is not ListingStatus.ACTIVE]
)
def test_only_active_listings_can_be_cancelled(
    donor_client: TestClient, db: Session, donor: User, status: ListingStatus
) -> None:
    listing = make_listing(db, donor_id=donor.id, status=status)
    response = donor_client.delete(f"{URL}/{listing.id}")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "listing_not_active"


def test_listings_are_newest_first(db: Session, donor: User) -> None:
    now = datetime.now(UTC)
    old = make_listing(db, donor_id=donor.id, created_at=now - timedelta(days=1))
    new = make_listing(db, donor_id=donor.id, created_at=now)
    assert list(listing_service.list_donor_listings(db, donor)) == [new, old]
