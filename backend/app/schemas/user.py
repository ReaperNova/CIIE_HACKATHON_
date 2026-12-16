import uuid

from pydantic import BaseModel, ConfigDict

from app.models.enums import UserRole, VerificationStatus


class _FromModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DonorProfileOut(_FromModel):
    organisation_name: str
    contact_information: str


class StudentProfileOut(_FromModel):
    college_name: str
    latitude: float
    longitude: float
    address: str


class NGOProfileOut(_FromModel):
    organisation_name: str
    registration_number: str
    verification_status: VerificationStatus
    authorised_representative: str
    latitude: float
    longitude: float
    address: str


class UserOut(_FromModel):
    """The signed-in user. Only the profile that matches the role is set."""

    id: uuid.UUID
    name: str
    email: str
    role: UserRole
    donor_profile: DonorProfileOut | None
    student_profile: StudentProfileOut | None
    ngo_profile: NGOProfileOut | None
