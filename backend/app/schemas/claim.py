import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field

from app.models import Claim
from app.models.enums import ClaimStatus, UserRole
from app.schemas.types import text

Reason = Annotated[str, text(1000)]


class ClaimCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    listing_id: uuid.UUID
    quantity: Annotated[int, Field(ge=1, le=100_000)]


class CollectIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    pickup_code: Annotated[str | None, Field(max_length=12)] = None


class ReportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: Reason


class _ClaimBase(BaseModel):
    id: uuid.UUID
    listing_id: uuid.UUID
    food_name: str
    quantity: int
    status: ClaimStatus
    pickup_deadline: datetime
    claimed_at: datetime
    collected_at: datetime | None


def _base(claim: Claim) -> dict:
    return {
        "id": claim.id,
        "listing_id": claim.listing_id,
        "food_name": claim.listing.food_name,
        "quantity": claim.quantity,
        "status": claim.status,
        "pickup_deadline": claim.listing.pickup_deadline,
        "claimed_at": claim.claimed_at,
        "collected_at": claim.collected_at,
    }


class MyClaimOut(_ClaimBase):
    """A claim as the student or NGO who made it sees it."""

    image_url: str
    donor_name: str
    pickup_address: str
    pickup_instructions: str
    latitude: float
    longitude: float
    # Only while the food is waiting to be collected.
    pickup_code: str | None

    @classmethod
    def of(cls, claim: Claim) -> Self:
        listing = claim.listing
        profile = listing.donor.donor_profile
        return cls(
            **_base(claim),
            image_url=listing.image_url,
            donor_name=profile.organisation_name if profile else listing.donor.name,
            pickup_address=listing.pickup_address,
            pickup_instructions=listing.pickup_instructions,
            latitude=listing.latitude,
            longitude=listing.longitude,
            pickup_code=claim.pickup_code if claim.status is ClaimStatus.RESERVED else None,
        )


class IncomingClaimOut(_ClaimBase):
    """A claim as the donor sees it. It never contains the pickup code: the receiver shows it."""

    claimer_name: str
    claimer_role: UserRole

    @classmethod
    def of(cls, claim: Claim) -> Self:
        ngo = claim.claimer.ngo_profile
        return cls(
            **_base(claim),
            claimer_name=ngo.organisation_name if ngo else claim.claimer.name,
            claimer_role=claim.claimer.role,
        )
