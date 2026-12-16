import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import User
from app.models.enums import UserRole, VerificationStatus
from tests.factories import bearer, make_active_listing, make_ngo, make_user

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
