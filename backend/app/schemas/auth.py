from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.models.enums import UserRole
from app.schemas.user import UserOut

Email = Annotated[EmailStr, AfterValidator(str.lower)]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


def _text(max_length: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)


Name = Annotated[str, _text(120)]
Organisation = Annotated[str, _text(200)]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Location(_Request):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    address: Annotated[str, _text(500)]


class _Registration(_Request):
    name: Name
    email: Email
    password: Password


class DonorRegistration(_Registration):
    role: Literal[UserRole.DONOR]
    organisation_name: Organisation
    contact_information: Organisation


class StudentRegistration(_Registration, _Location):
    role: Literal[UserRole.STUDENT]
    college_name: Organisation
    accepts_no_reselling: Literal[True]


class NGORegistration(_Registration, _Location):
    role: Literal[UserRole.NGO]
    organisation_name: Organisation
    registration_number: Annotated[str, _text(100)]
    authorised_representative: Name


# ADMIN is deliberately absent: admins come from seed.py only.
Registration = Annotated[
    DonorRegistration | StudentRegistration | NGORegistration, Field(discriminator="role")
]


class LoginRequest(_Request):
    email: Email
    password: Annotated[str, StringConstraints(max_length=128)]


class RefreshRequest(_Request):
    refresh_token: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"


class AuthResponse(TokenPair):
    user: UserOut
