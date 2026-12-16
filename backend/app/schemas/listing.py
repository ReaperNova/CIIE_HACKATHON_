import uuid
from datetime import datetime
from typing import Annotated

from fastapi import UploadFile
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.models.enums import AIApprovalStatus, AllocationStatus, AllocationType, ListingStatus
from app.schemas.types import Address, Latitude, Longitude, text

Portions = Annotated[int, Field(ge=0, le=100_000)]
Instructions = Annotated[str, text(1000)]


class ListingCreate(BaseModel):
    """Multipart form. Rules that compare fields live in the listing service."""

    model_config = ConfigDict(extra="forbid")

    photo: UploadFile
    food_name: Annotated[str, text(200)]
    description: Annotated[str | None, Field(max_length=2000)] = None
    total_quantity: Annotated[Portions, Field(ge=1)]
    student_quantity: Portions
    ngo_quantity: Portions
    prepared_at: AwareDatetime
    pickup_deadline: AwareDatetime
    pickup_address: Address
    pickup_instructions: Instructions
    latitude: Latitude
    longitude: Longitude


class ListingUpdate(BaseModel):
    """Only the pickup point can change: the AI check covers every other detail."""

    model_config = ConfigDict(extra="forbid")

    pickup_instructions: Instructions


class AllocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    allocation_type: AllocationType
    allocated_quantity: int
    available_quantity: int
    reserved_quantity: int
    collected_quantity: int
    status: AllocationStatus


class DonorAllocationOut(AllocationOut):
    listing_id: uuid.UUID


class DonorListingOut(BaseModel):
    """A listing as its own donor sees it."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    food_name: str
    description: str | None
    image_url: str
    prepared_at: datetime
    pickup_deadline: datetime
    pickup_address: str
    pickup_instructions: str
    latitude: float
    longitude: float
    total_quantity: int
    status: ListingStatus
    ai_approval_status: AIApprovalStatus
    ai_rejection_reason: str | None
    created_at: datetime
    allocations: list[AllocationOut]


class ReceiverListingOut(BaseModel):
    """A listing as a student or NGO sees it. Only their own channel's portions appear."""

    id: uuid.UUID
    donor_name: str
    food_name: str
    description: str | None
    image_url: str
    prepared_at: datetime
    pickup_deadline: datetime
    pickup_address: str
    pickup_instructions: str
    latitude: float
    longitude: float
    available_quantity: int
    distance_km: float


class ReceiverListingDetail(ReceiverListingOut):
    """Adds what this receiver can still claim."""

    claimable_quantity: int
    request_open: bool


class NearbyListings(BaseModel):
    radius_km: float
    listings: list[ReceiverListingOut]
