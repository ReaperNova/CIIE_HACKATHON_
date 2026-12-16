import uuid
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, Form, status

from app.api.deps import DB, require_role
from app.core.config import get_settings
from app.models import Listing, User
from app.models.enums import UserRole
from app.schemas.listing import DonorListingOut, ListingCreate, ListingUpdate
from app.services import listing as listing_service
from app.services.storage import ImageStorage, get_storage

router = APIRouter(prefix="/listings", tags=["listings"])

Donor = Annotated[User, Depends(require_role(UserRole.DONOR))]


@router.post("", status_code=status.HTTP_201_CREATED, response_model=DonorListingOut)
def create_listing(
    donor: Donor,
    db: DB,
    storage: Annotated[ImageStorage, Depends(get_storage)],
    data: Annotated[ListingCreate, Form(media_type="multipart/form-data")],
) -> Listing:
    # One byte past the limit is enough to know that the photo is too large.
    photo = data.photo.file.read(get_settings().max_image_mb * 1024 * 1024 + 1)
    return listing_service.create_listing(db, donor, data, photo, storage)


@router.get("", response_model=list[DonorListingOut])
def list_my_listings(donor: Donor, db: DB) -> Sequence[Listing]:
    return listing_service.list_donor_listings(db, donor)


@router.get("/{listing_id}", response_model=DonorListingOut)
def get_listing(listing_id: uuid.UUID, donor: Donor, db: DB) -> Listing:
    return listing_service.get_donor_listing(db, donor, listing_id)


@router.patch("/{listing_id}", response_model=DonorListingOut)
def update_listing(listing_id: uuid.UUID, data: ListingUpdate, donor: Donor, db: DB) -> Listing:
    return listing_service.update_pickup_instructions(
        db, donor, listing_id, data.pickup_instructions
    )


@router.delete("/{listing_id}", response_model=DonorListingOut)
def cancel_listing(listing_id: uuid.UUID, donor: Donor, db: DB) -> Listing:
    return listing_service.cancel_listing(db, donor, listing_id)
