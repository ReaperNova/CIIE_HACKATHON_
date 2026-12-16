import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models import DistributionAllocation, Listing, User
from app.models.enums import AllocationType, UserRole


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
