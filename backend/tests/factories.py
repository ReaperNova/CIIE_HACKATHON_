import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.security import TokenType, create_token
from app.models import (
    DistributionAllocation,
    DonorProfile,
    Listing,
    NGOProfile,
    StudentProfile,
    User,
)
from app.models.enums import AllocationType, ListingStatus, UserRole, VerificationStatus

# KES College, Mumbai. One kilometre north is about 0.009 degrees of latitude.
LATITUDE, LONGITUDE = 19.2, 72.85
KM = 1 / 111.195


class FakeStorage:
    """Keeps photos in memory instead of Supabase."""

    def __init__(self) -> None:
        self.photos: dict[str, bytes] = {}

    def upload(self, content: bytes, content_type: str) -> str:
        url = f"https://storage.test/{uuid.uuid4()}"
        self.photos[url] = content
        return url

    def delete(self, url: str) -> None:
        self.photos.pop(url, None)


def bearer(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_token(user.id, user.role, TokenType.ACCESS)}"}


def make_user(db: Session, role: UserRole = UserRole.DONOR, **overrides) -> User:
    values = {
        "name": "Test User",
        "email": f"{uuid.uuid4()}@example.com",
        "password_hash": "not-a-real-hash",
        "role": role,
    }
    user = User(**(values | overrides))
    db.add(user)
    db.flush()
    return user


def make_donor(db: Session) -> User:
    return make_user(
        db,
        donor_profile=DonorProfile(
            organisation_name="KES College Canteen", contact_information="022 0000 0000"
        ),
    )


def make_student(db: Session, km_north: float = 0) -> User:
    return make_user(
        db,
        UserRole.STUDENT,
        student_profile=StudentProfile(
            college_name="KES College",
            latitude=LATITUDE + km_north * KM,
            longitude=LONGITUDE,
            address="Mumbai",
        ),
    )


def make_ngo(
    db: Session,
    km_north: float = 0,
    status: VerificationStatus = VerificationStatus.VERIFIED,
) -> User:
    return make_user(
        db,
        UserRole.NGO,
        ngo_profile=NGOProfile(
            organisation_name="Food For All",
            registration_number="MH/2020/1234",
            verification_status=status,
            authorised_representative="Ravi",
            latitude=LATITUDE + km_north * KM,
            longitude=LONGITUDE,
            address="Mumbai",
        ),
    )


def make_active_listing(db: Session, students: int = 40, ngos: int = 60, **overrides) -> Listing:
    """An approved listing with both allocations, open for claims."""
    values = {"status": ListingStatus.ACTIVE, "total_quantity": students + ngos}
    listing = make_listing(db, **(values | overrides))
    for allocation_type, quantity in (
        (AllocationType.STUDENT, students),
        (AllocationType.NGO, ngos),
    ):
        make_allocation(
            db,
            listing,
            allocation_type=allocation_type,
            allocated_quantity=quantity,
            available_quantity=quantity,
        )
    return listing


def make_listing(db: Session, **overrides) -> Listing:
    now = datetime.now(UTC)
    values = {
        "food_name": "Paneer Thali",
        "image_url": "https://example.com/thali.jpg",
        "prepared_at": now - timedelta(hours=1),
        "pickup_deadline": now + timedelta(hours=3),
        "pickup_address": "KES College, Mumbai",
        "pickup_instructions": "Main Canteen, Ground Floor",
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "total_quantity": 100,
    }
    if "donor_id" not in overrides:
        values["donor_id"] = make_donor(db).id
    listing = Listing(**(values | overrides))
    db.add(listing)
    db.flush()
    return listing


def make_allocation(db: Session, listing: Listing, **overrides) -> DistributionAllocation:
    values = {
        "listing_id": listing.id,
        "allocation_type": AllocationType.STUDENT,
        "allocated_quantity": 40,
        "available_quantity": 40,
    }
    allocation = DistributionAllocation(**(values | overrides))
    db.add(allocation)
    db.flush()
    return allocation
