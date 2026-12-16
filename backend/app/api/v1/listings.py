import uuid
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, Form, status

from app.api.deps import DB, require_role
from app.core.config import get_settings
from app.models import Listing, User
from app.models.enums import UserRole
from app.schemas.claim import ReportIn
from app.schemas.listing import (
    DonorListingOut,
    ListingCreate,
    ListingUpdate,
    NearbyListings,
    ReceiverListingDetail,
)
from app.services import claim as claim_service
from app.services import discovery as discovery_service
from app.services import listing as listing_service
from app.services import report as report_service
from app.services import transfer as transfer_service
from app.services.storage import ImageStorage, get_storage

router = APIRouter(prefix="/listings", tags=["listings"])

Donor = Annotated[User, Depends(require_role(UserRole.DONOR))]
Receiver = Annotated[User, Depends(require_role(UserRole.STUDENT, UserRole.NGO))]
DonorOrReceiver = Annotated[
    User, Depends(require_role(UserRole.DONOR, UserRole.STUDENT, UserRole.NGO))
]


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


# Declared before /{listing_id}, which would otherwise capture "nearby".
@router.get("/nearby")
def list_nearby(receiver: Receiver, db: DB) -> NearbyListings:
    return discovery_service.find_nearby(db, receiver)


@router.get("/{listing_id}")
def get_listing(
    listing_id: uuid.UUID, user: DonorOrReceiver, db: DB
) -> DonorListingOut | ReceiverListingDetail:
    if user.role is UserRole.DONOR:
        return DonorListingOut.model_validate(
            listing_service.get_donor_listing(db, user, listing_id)
        )
    listing = discovery_service.get_visible_listing(db, user, listing_id)
    limits = claim_service.get_limits(db, user, listing_id, listing.available_quantity)
    return ReceiverListingDetail(
        **listing.model_dump(),
        claimable_quantity=limits.quantity,
        request_open=limits.request_open,
    )


@router.post("/{listing_id}/report", status_code=status.HTTP_204_NO_CONTENT)
def report_listing(listing_id: uuid.UUID, data: ReportIn, receiver: Receiver, db: DB) -> None:
    report_service.report_listing(db, receiver, listing_id, data.reason)


@router.patch("/{listing_id}", response_model=DonorListingOut)
def update_listing(listing_id: uuid.UUID, data: ListingUpdate, donor: Donor, db: DB) -> Listing:
    return listing_service.update_pickup_instructions(
        db, donor, listing_id, data.pickup_instructions
    )


@router.delete("/{listing_id}", response_model=DonorListingOut)
def cancel_listing(listing_id: uuid.UUID, donor: Donor, db: DB) -> Listing:
    return listing_service.cancel_listing(db, donor, listing_id)


@router.post("/{listing_id}/release-student-allocation", response_model=DonorListingOut)
def release_student_allocation(listing_id: uuid.UUID, donor: Donor, db: DB) -> Listing:
    return transfer_service.release_by_donor(db, donor, listing_id)
