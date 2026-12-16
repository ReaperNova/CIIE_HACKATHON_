import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Claim, Listing, Notification, User
from app.models.enums import (
    AccountStatus,
    AIApprovalStatus,
    AllocationStatus,
    ClaimStatus,
    ListingStatus,
    UserRole,
    VerificationStatus,
)
from tests.factories import bearer, make_active_listing, make_ngo, make_student, make_user
from tests.inventory import closing_in

URL = "/api/v1/admin/ngos"


@pytest.fixture
def admin(db: Session) -> User:
    return make_user(db, UserRole.ADMIN)


def test_admin_sees_only_pending_ngos(client: TestClient, db: Session, admin: User) -> None:
    pending = make_ngo(db, status=VerificationStatus.PENDING)
    make_ngo(db, status=VerificationStatus.VERIFIED)
    make_ngo(db, status=VerificationStatus.REJECTED)
    (item,) = client.get(f"{URL}/pending", headers=bearer(admin)).json()
    assert item["registration_number"] == "MH/2020/1234"
    assert item["user"] == {"name": pending.name, "email": pending.email}


def test_verification_unlocks_bulk_food(client: TestClient, db: Session, admin: User) -> None:
    make_active_listing(db)
    ngo = make_ngo(db, status=VerificationStatus.PENDING)
    feed = "/api/v1/listings/nearby"
    assert client.get(feed, headers=bearer(ngo)).status_code == 403

    url = f"{URL}/{ngo.ngo_profile.id}/verify"
    response = client.patch(url, json={"status": "VERIFIED"}, headers=bearer(admin))
    assert response.json()["verification_status"] == "VERIFIED"
    assert len(client.get(feed, headers=bearer(ngo)).json()["listings"]) == 1

    client.patch(url, json={"status": "REJECTED"}, headers=bearer(admin))
    assert client.get(feed, headers=bearer(ngo)).status_code == 403


def test_invalid_decisions(client: TestClient, db: Session, admin: User) -> None:
    ngo = make_ngo(db, status=VerificationStatus.PENDING)
    url = f"{URL}/{ngo.ngo_profile.id}/verify"
    assert client.patch(url, json={"status": "PENDING"}, headers=bearer(admin)).status_code == 422
    missing = f"{URL}/{uuid.uuid4()}/verify"
    body = {"status": "VERIFIED"}
    assert client.patch(missing, json=body, headers=bearer(admin)).status_code == 404


@pytest.mark.parametrize("role", [UserRole.DONOR, UserRole.STUDENT, UserRole.NGO])
def test_only_admins_can_verify(client: TestClient, db: Session, role: UserRole) -> None:
    ngo = make_ngo(db, status=VerificationStatus.PENDING)
    user = ngo if role is UserRole.NGO else make_user(db, role)
    url = f"{URL}/{ngo.ngo_profile.id}/verify"
    body = {"status": "VERIFIED"}
    assert client.patch(url, json=body, headers=bearer(user)).status_code == 403
    assert client.get(f"{URL}/pending", headers=bearer(user)).status_code == 403
    db.refresh(ngo.ngo_profile)
    assert ngo.ngo_profile.verification_status is VerificationStatus.PENDING


# --- reviewing donations ---

LISTINGS = "/api/v1/admin/listings"


def held(db: Session, **overrides) -> Listing:
    listing = make_active_listing(
        db,
        status=ListingStatus.PENDING_AI,
        ai_approval_status=AIApprovalStatus.NEEDS_REVIEW,
        ai_review_note="The text check looks fine.",
        **overrides,
    )
    for allocation in listing.allocations:
        allocation.status = AllocationStatus.CLOSED
    db.commit()
    return listing


def test_approved_donation_is_published_and_announced(
    client: TestClient, db: Session, admin: User
) -> None:
    student, listing = make_student(db), held(db)
    (item,) = client.get(f"{LISTINGS}/review", headers=bearer(admin)).json()
    assert item["ai_review_note"] == "The text check looks fine."
    assert item["donor_name"] == "KES College Canteen"

    url = f"{LISTINGS}/{listing.id}/review"
    response = client.patch(url, json={"status": "APPROVED"}, headers=bearer(admin))
    assert response.json()["status"] == "ACTIVE"
    assert len(client.get("/api/v1/listings/nearby", headers=bearer(student)).json()["listings"])
    assert db.scalars(select(Notification)).one().user_id == student.id
    again = client.patch(url, json={"status": "APPROVED"}, headers=bearer(admin))
    assert again.status_code == 409
    assert client.get(f"{LISTINGS}/review", headers=bearer(admin)).json() == []


def test_rejected_donation_needs_a_reason_that_the_donor_sees(
    client: TestClient, db: Session, admin: User, donor: User
) -> None:
    listing = held(db, donor_id=donor.id)
    url = f"{LISTINGS}/{listing.id}/review"
    for body in ({"status": "REJECTED"}, {"status": "REJECTED", "reason": "  "}):
        assert client.patch(url, json=body, headers=bearer(admin)).status_code == 422
    body = {"status": "REJECTED", "reason": "The food looks spoiled."}
    assert client.patch(url, json=body, headers=bearer(admin)).status_code == 200
    seen = client.get(f"/api/v1/listings/{listing.id}", headers=bearer(donor)).json()
    assert (seen["status"], seen["ai_rejection_reason"]) == ("AI_REJECTED", body["reason"])


@pytest.mark.parametrize(
    "overrides",
    [{"ai_approval_status": AIApprovalStatus.PENDING}, {"status": ListingStatus.CANCELLED}],
)
def test_only_donations_held_for_review_can_be_decided(
    client: TestClient, db: Session, admin: User, overrides: dict
) -> None:
    values = {"status": ListingStatus.PENDING_AI} | overrides
    listing = make_active_listing(db, **values)
    url = f"{LISTINGS}/{listing.id}/review"
    body = {"status": "APPROVED"}
    assert client.patch(url, json=body, headers=bearer(admin)).status_code == 409


def test_expired_donation_cannot_be_approved(client: TestClient, db: Session, admin: User) -> None:
    listing = held(db, **closing_in(-1))
    url = f"{LISTINGS}/{listing.id}/review"
    body = {"status": "APPROVED"}
    assert client.patch(url, json=body, headers=bearer(admin)).status_code == 409


# --- users and reports ---


def test_suspension_blocks_the_user_and_hides_their_food(
    client: TestClient, db: Session, admin: User, donor: User
) -> None:
    make_active_listing(db, donor_id=donor.id)
    student = make_student(db)
    feed = "/api/v1/listings/nearby"
    url = f"/api/v1/admin/users/{donor.id}/status"
    client.patch(url, json={"status": "SUSPENDED"}, headers=bearer(admin))
    assert client.get("/api/v1/listings", headers=bearer(donor)).status_code == 403
    assert client.get(feed, headers=bearer(student)).json()["listings"] == []
    client.patch(url, json={"status": "ACTIVE"}, headers=bearer(admin))
    assert client.get("/api/v1/listings", headers=bearer(donor)).status_code == 200
    assert len(client.get(feed, headers=bearer(student)).json()["listings"]) == 1


def test_admin_accounts_cannot_be_suspended(client: TestClient, admin: User) -> None:
    url = f"/api/v1/admin/users/{admin.id}/status"
    response = client.patch(url, json={"status": "SUSPENDED"}, headers=bearer(admin))
    assert response.status_code == 409


def test_user_list_shows_activity_and_can_be_searched(
    client: TestClient, db: Session, admin: User, donor: User
) -> None:
    listing = make_active_listing(db, donor_id=donor.id)
    student = make_student(db)
    for status, quantity, cancelled_by in (
        (ClaimStatus.RESERVED, 2, None),
        (ClaimStatus.COLLECTED, 1, None),
        (ClaimStatus.EXPIRED, 2, None),
        (ClaimStatus.CANCELLED, 1, student.id),
        (ClaimStatus.CANCELLED, 1, donor.id),
        (ClaimStatus.CANCELLED, 1, None),
    ):
        db.add(
            Claim(
                listing_id=listing.id,
                allocation_id=listing.allocations[0].id,
                claimer_id=student.id,
                quantity=quantity,
                status=status,
                cancelled_by_id=cancelled_by,
            )
        )
    db.commit()

    def search(text: str) -> list[dict]:
        params = {"search": text}
        return client.get("/api/v1/admin/users", params=params, headers=bearer(admin)).json()

    (found,) = search(student.email.upper())
    assert (found["portions_claimed"], found["not_collected"], found["cancelled"]) == (3, 1, 1)
    assert [user["id"] for user in search("college canteen")] == [str(donor.id)]
    assert search("100%") == []
    assert len(search("")) == 3


def test_reports_reach_the_admin_and_suspend_nobody(
    client: TestClient, db: Session, admin: User, donor: User
) -> None:
    listing = make_active_listing(db, donor_id=donor.id)
    student = make_student(db)
    body = {"listing_id": str(listing.id), "quantity": 1}
    claim = client.post("/api/v1/claims", json=body, headers=bearer(student)).json()

    by_student = f"/api/v1/listings/{listing.id}/report"
    by_donor = f"/api/v1/claims/{claim['id']}/report"
    reason = {"reason": "Sold the food"}
    assert client.post(by_student, json=reason, headers=bearer(student)).status_code == 204
    assert client.post(by_student, json=reason, headers=bearer(student)).status_code == 409
    assert client.post(by_donor, json=reason, headers=bearer(donor)).status_code == 204
    assert client.post(by_donor, json=reason, headers=bearer(make_student(db))).status_code == 404
    assert client.post(by_donor, json={"reason": " "}, headers=bearer(donor)).status_code == 422

    url = "/api/v1/admin/reports"
    reports = client.get(url, headers=bearer(admin)).json()
    assert {report["reported_user"]["id"] for report in reports} == {
        str(donor.id),
        str(student.id),
    }
    db.refresh(donor)
    assert donor.account_status is AccountStatus.ACTIVE

    decision = {"status": "DISMISSED"}
    client.patch(f"{url}/{reports[0]['id']}", json=decision, headers=bearer(admin))
    assert len(client.get(url, headers=bearer(admin)).json()) == 1


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "listings"),
        ("GET", "listings/review"),
        ("PATCH", f"listings/{uuid.uuid4()}/review"),
        ("GET", "users"),
        ("PATCH", f"users/{uuid.uuid4()}/status"),
        ("GET", "reports"),
        ("PATCH", f"reports/{uuid.uuid4()}"),
    ],
)
def test_admin_endpoints_refuse_everyone_else(
    client: TestClient, db: Session, donor: User, method: str, path: str
) -> None:
    url = f"/api/v1/admin/{path}"
    assert client.request(method, url, json={}).status_code == 401
    for user in (donor, make_student(db), make_ngo(db)):
        assert client.request(method, url, json={}, headers=bearer(user)).status_code == 403
