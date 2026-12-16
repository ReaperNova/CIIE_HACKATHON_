import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models import AbuseReport, Listing
from app.models.enums import (
    AbuseReportStatus,
    AccountStatus,
    AIApprovalStatus,
    ListingStatus,
    UserRole,
    VerificationStatus,
)
from app.schemas.listing import AllocationOut


class _FromModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Person(_FromModel):
    id: uuid.UUID
    name: str
    email: str
    role: UserRole


class NGOContact(_FromModel):
    name: str
    email: str


class NGOReviewOut(_FromModel):
    id: uuid.UUID
    organisation_name: str
    registration_number: str
    verification_status: VerificationStatus
    authorised_representative: str
    address: str
    created_at: datetime
    user: NGOContact


class NGODecision(_Request):
    status: Literal[VerificationStatus.VERIFIED, VerificationStatus.REJECTED]


class AdminListingOut(_FromModel):
    id: uuid.UUID
    donor_name: str
    food_name: str
    description: str | None
    image_url: str
    prepared_at: datetime
    pickup_deadline: datetime
    pickup_address: str
    status: ListingStatus
    ai_approval_status: AIApprovalStatus
    ai_rejection_reason: str | None
    ai_review_note: str | None
    created_at: datetime
    allocations: list[AllocationOut]

    @classmethod
    def of(cls, listing: Listing) -> Self:
        profile = listing.donor.donor_profile
        fields = {name: getattr(listing, name) for name in cls.model_fields if name != "donor_name"}
        return cls(
            donor_name=profile.organisation_name if profile else listing.donor.name, **fields
        )


class ListingReview(_Request):
    status: Literal[AIApprovalStatus.APPROVED, AIApprovalStatus.REJECTED]
    # The donor sees this, so a rejection must say why.
    reason: Annotated[str | None, Field(max_length=500)] = None

    @model_validator(mode="after")
    def require_reason(self) -> Self:
        self.reason = (self.reason or "").strip() or None
        if self.status is AIApprovalStatus.REJECTED and not self.reason:
            raise ValueError("Tell the donor why.")
        return self


class AdminUserOut(Person):
    """A user with the numbers that help an admin to spot misuse."""

    account_status: AccountStatus
    created_at: datetime
    organisation: str | None
    portions_claimed: int
    not_collected: int
    cancelled: int
    open_reports: int


class UserStatusUpdate(_Request):
    status: AccountStatus


class ReportOut(_FromModel):
    id: uuid.UUID
    reported_user: Person
    reporter: Person
    food_name: str | None
    reason: str
    status: AbuseReportStatus
    created_at: datetime

    @classmethod
    def of(cls, report: AbuseReport) -> Self:
        return cls(
            id=report.id,
            reported_user=Person.model_validate(report.reported_user),
            reporter=Person.model_validate(report.reporter),
            food_name=report.listing.food_name if report.listing else None,
            reason=report.reason,
            status=report.status,
            created_at=report.created_at,
        )


class ReportDecision(_Request):
    status: Literal[AbuseReportStatus.RESOLVED, AbuseReportStatus.DISMISSED]
