import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.models.enums import VerificationStatus


class NGOContact(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    email: str


class NGOReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organisation_name: str
    registration_number: str
    verification_status: VerificationStatus
    authorised_representative: str
    address: str
    created_at: datetime
    user: NGOContact


class NGODecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal[VerificationStatus.VERIFIED, VerificationStatus.REJECTED]
