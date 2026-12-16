import uuid
from enum import StrEnum

from pydantic import AwareDatetime, BaseModel, Field


class Status(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class SubmissionIn(BaseModel):
    """What the backend sends (docs/MASTER_PROMPT.md, section 10). The pickup location is also
    sent, but no check needs it, so it is neither read nor stored."""

    listing_id: uuid.UUID
    food_name: str = Field(min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=4000)
    image_url: str = Field(min_length=1, max_length=2000)
    prepared_at: AwareDatetime
    pickup_deadline: AwareDatetime
    total_quantity: int = Field(gt=0)


class SubmissionOut(BaseModel):
    submission_id: uuid.UUID
    status: Status


class StatusOut(BaseModel):
    status: Status
    reason: str | None = None
