"""What students and verified NGOs can see near them."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import DistributionAllocation, DonorProfile, Listing, User
from app.models.enums import AccountStatus, AllocationStatus, ListingStatus
from app.schemas.listing import NearbyListings, ReceiverListingOut
from app.services.location import Receiver, distance_km, get_receiver, within_radius


def find_nearby(db: Session, user: User) -> NearbyListings:
    """Food the user can claim now, nearest first."""
    receiver = get_receiver(user)
    rows = db.execute(
        _visible_to(receiver)
        .where(DistributionAllocation.available_quantity > 0)
        .order_by("distance_km", Listing.pickup_deadline)
    )
    return NearbyListings(radius_km=receiver.radius_km, listings=[_to_schema(*row) for row in rows])


def get_visible_listing(db: Session, user: User, listing_id: uuid.UUID) -> ReceiverListingOut:
    """One listing, also when its last portion has just been claimed."""
    row = db.execute(_visible_to(get_receiver(user)).where(Listing.id == listing_id)).one_or_none()
    if row is None:
        raise NotFoundError("This food is no longer available to you.")
    return _to_schema(*row)


def _visible_to(receiver: Receiver) -> Select[tuple[Listing, int, str, float]]:
    point = (receiver.latitude, receiver.longitude)
    return (
        select(
            Listing,
            DistributionAllocation.available_quantity,
            DonorProfile.organisation_name,
            distance_km(Listing.latitude, Listing.longitude, *point).label("distance_km"),
        )
        .join(DistributionAllocation, DistributionAllocation.listing_id == Listing.id)
        .join(DonorProfile, DonorProfile.user_id == Listing.donor_id)
        .join(User, User.id == Listing.donor_id)
        .where(
            User.account_status == AccountStatus.ACTIVE,
            Listing.status == ListingStatus.ACTIVE,
            Listing.pickup_deadline > datetime.now(UTC),
            DistributionAllocation.allocation_type == receiver.channel,
            DistributionAllocation.status == AllocationStatus.ACTIVE,
            DistributionAllocation.allocated_quantity > 0,
            within_radius(Listing.latitude, Listing.longitude, *point, receiver.radius_km),
        )
    )


def _to_schema(
    listing: Listing, available: int, donor_name: str, distance: float
) -> ReceiverListingOut:
    return ReceiverListingOut(
        id=listing.id,
        donor_name=donor_name,
        food_name=listing.food_name,
        description=listing.description,
        image_url=listing.image_url,
        prepared_at=listing.prepared_at,
        pickup_deadline=listing.pickup_deadline,
        pickup_address=listing.pickup_address,
        pickup_instructions=listing.pickup_instructions,
        latitude=listing.latitude,
        longitude=listing.longitude,
        available_quantity=available,
        distance_km=round(distance, 1),
    )
