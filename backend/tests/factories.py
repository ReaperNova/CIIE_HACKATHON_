import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.security import TokenType, create_token
from app.models import DistributionAllocation, Listing, User
from app.models.enums import AllocationType, UserRole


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


def make_listing(db: Session, **overrides) -> Listing:
    now = datetime.now(UTC)
    values = {
        "food_name": "Paneer Thali",
        "image_url": "https://example.com/thali.jpg",
        "prepared_at": now - timedelta(hours=1),
        "pickup_deadline": now + timedelta(hours=3),
        "pickup_address": "KES College, Mumbai",
        "pickup_instructions": "Main Canteen, Ground Floor",
        "latitude": 19.2,
        "longitude": 72.85,
        "total_quantity": 100,
    }
    if "donor_id" not in overrides:
        values["donor_id"] = make_user(db).id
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
