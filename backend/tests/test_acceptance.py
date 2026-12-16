"""The final expected workflow in docs/MASTER_PROMPT.md, section 21, through the public API."""

import io
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.models import Listing
from app.models.enums import AIApprovalStatus, AllocationType
from app.services.ai_integration import MockAIClient, process_pending_listings
from app.services.expiry import expire_due
from app.services.seed import ensure_admin
from tests.factories import LATITUDE, LONGITUDE
from tests.inventory import counts

PASSWORD = "acceptance-test-1"
POINT = {"latitude": LATITUDE, "longitude": LONGITUDE, "address": "Mumbai"}


@pytest.fixture
def call(client: TestClient):
    def send(method: str, path: str, token: str | None = None, expect: int = 200, **body):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        response = client.request(method, f"/api/v1{path}", headers=headers, **body)
        assert response.status_code == expect, response.text
        return response.json() if response.content else None

    return send


def test_food_goes_from_donor_to_students_and_ngo(call, db: Session) -> None:
    def register(email: str, **details) -> str:
        data = {"name": "Asha", "email": email, "password": PASSWORD, **details}
        return call("POST", "/auth/register", expect=201, json=data)["access_token"]

    def titles(token: str) -> list[str]:
        items = call("GET", "/notifications", token)
        items = items["notifications"] if isinstance(items, dict) else items
        return [item["notification_type"] for item in items]

    # Accounts. The admin verifies the NGO.
    ensure_admin(db, "admin@example.com", PASSWORD)
    login = {"email": "admin@example.com", "password": PASSWORD}
    admin = call("POST", "/auth/login", json=login)["access_token"]
    donor = register(
        "donor@example.com", role="DONOR", organisation_name="Canteen", contact_information="x"
    )
    student = register(
        "student@example.com",
        role="STUDENT",
        college_name="KES",
        accepts_no_reselling=True,
        **POINT,
    )
    ngo = register(
        "ngo@example.com",
        role="NGO",
        organisation_name="Food For All",
        registration_number="MH/1",
        authorised_representative="Ravi",
        **POINT,
    )
    (profile,) = call("GET", "/admin/ngos/pending", admin)
    verify = f"/admin/ngos/{profile['id']}/verify"
    call("PATCH", verify, admin, json={"status": "VERIFIED"})

    # The donor posts 10 portions: 4 for students and 6 for NGOs.
    now, photo = datetime.now(UTC), io.BytesIO()
    Image.new("RGB", (20, 20), "orange").save(photo, "JPEG")
    form = {
        "food_name": "Paneer Thali",
        "total_quantity": 10,
        "student_quantity": 4,
        "ngo_quantity": 6,
        "prepared_at": (now - timedelta(hours=1)).isoformat(),
        "pickup_deadline": (now + timedelta(hours=4)).isoformat(),
        "pickup_address": "KES College",
        "pickup_instructions": "Main canteen",
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
    }
    files = {"photo": ("a.jpg", photo.getvalue())}
    posted = call("POST", "/listings", donor, expect=201, data=form, files=files)
    assert posted["status"] == "PENDING_AI"
    assert call("GET", "/listings/nearby", student)["listings"] == []

    # The AI approves it, and both channels hear about it.
    process_pending_listings(db, MockAIClient(AIApprovalStatus.APPROVED))
    assert titles(student) == ["NEW_FOOD_STUDENT"]
    assert titles(ngo) == ["NEW_FOOD_NGO"]
    listing = db.get_one(Listing, posted["id"])

    # The student reserves 2. The NGO's request for 6 holds nothing until the donor accepts.
    order = {"listing_id": posted["id"]}
    reserved = call("POST", "/claims", student, expect=201, json=order | {"quantity": 2})
    asked = call("POST", "/claims", ngo, expect=201, json=order | {"quantity": 6})
    assert (reserved["status"], asked["status"]) == ("RESERVED", "REQUESTED")
    assert counts(db, listing, AllocationType.NGO) == (6, 6, 0, 0)
    call("POST", f"/claims/{asked['id']}/accept", donor)

    # The 2 unclaimed student portions move to NGOs, and no portion is created.
    call("POST", f"/listings/{posted['id']}/release-student-allocation", donor)
    assert counts(db, listing, AllocationType.STUDENT) == (2, 0, 2, 0)
    assert counts(db, listing, AllocationType.NGO) == (8, 2, 6, 0)

    # Both collect. The student shows the pickup code.
    (mine,) = call("GET", "/claims/my", student)
    code = {"pickup_code": mine["pickup_code"]}
    call("POST", f"/claims/{reserved['id']}/collect", donor, json=code)
    call("POST", f"/claims/{asked['id']}/collect", donor, json={})

    # The last 2 portions are not taken, so the deadline closes the listing.
    listing.prepared_at = now - timedelta(hours=3)
    listing.pickup_deadline = now - timedelta(minutes=1)
    db.commit()
    expire_due(db)
    assert call("GET", f"/listings/{posted['id']}", donor)["status"] == "EXPIRED"
    assert counts(db, listing, AllocationType.STUDENT) == (2, 0, 0, 2)
    assert counts(db, listing, AllocationType.NGO) == (8, 0, 0, 6)
    assert "DONATION_EXPIRED" in titles(donor)
    assert {claim["status"] for claim in call("GET", "/claims/incoming", donor)} == {"COLLECTED"}
