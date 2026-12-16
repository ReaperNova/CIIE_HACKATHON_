"""Distance rules for discovery."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import ColumnElement, Float, and_, func, literal, select, true
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.core.config import get_settings
from app.core.errors import ForbiddenError
from app.models import NGOProfile, StudentProfile, User
from app.models.enums import AccountStatus, AllocationType, UserRole, VerificationStatus
from app.schemas.location import LocationUpdate

EARTH_RADIUS_KM = 6371.0
# A little under the true length, so the latitude filter never drops a valid match.
MIN_KM_PER_DEGREE = 110.0

Column = InstrumentedAttribute[float]


@dataclass(frozen=True)
class Receiver:
    """Where a receiver is, and which portions they may see."""

    channel: AllocationType
    latitude: float
    longitude: float
    radius_km: float


def get_receiver(user: User) -> Receiver:
    """Check that the user may receive food. NGOs must be verified first."""
    settings = get_settings()
    if user.role is UserRole.STUDENT and (student := user.student_profile):
        return Receiver(
            AllocationType.STUDENT,
            student.latitude,
            student.longitude,
            settings.student_radius_km,
        )
    if user.role is UserRole.NGO and (ngo := user.ngo_profile):
        if ngo.verification_status is not VerificationStatus.VERIFIED:
            raise ForbiddenError(
                "Your organisation must be verified before it can collect in bulk.",
                "ngo_not_verified",
            )
        return Receiver(AllocationType.NGO, ngo.latitude, ngo.longitude, settings.ngo_radius_km)
    raise ForbiddenError("Your account type cannot do this.", "wrong_role")


def find_receivers(
    db: Session, channel: AllocationType, latitude: float, longitude: float
) -> Sequence[uuid.UUID]:
    """Ids of the users who may claim food at this point from this channel."""
    settings = get_settings()
    if channel is AllocationType.STUDENT:
        profile, role = StudentProfile, UserRole.STUDENT
        radius_km, extra = settings.student_radius_km, true()
    else:
        profile, role = NGOProfile, UserRole.NGO
        radius_km = settings.ngo_radius_km
        extra = NGOProfile.verification_status == VerificationStatus.VERIFIED
    return db.scalars(
        select(User.id)
        .join(profile, profile.user_id == User.id)
        .where(
            User.role == role,
            User.account_status == AccountStatus.ACTIVE,
            extra,
            within_radius(profile.latitude, profile.longitude, latitude, longitude, radius_km),
        )
    ).all()


def distance_km(
    latitude: Column, longitude: Column, from_latitude: float, from_longitude: float
) -> ColumnElement[float]:
    """Haversine distance between a row's coordinates and a fixed point."""
    latitude_delta = func.radians(latitude - from_latitude)
    longitude_delta = func.radians(longitude - from_longitude)
    a = func.power(func.sin(latitude_delta / 2), 2) + (
        func.cos(func.radians(literal(from_latitude, Float)))
        * func.cos(func.radians(latitude))
        * func.power(func.sin(longitude_delta / 2), 2)
    )
    # Rounding can push `a` just above 1 for opposite points, which asin rejects.
    return 2 * EARTH_RADIUS_KM * func.asin(func.sqrt(func.least(1.0, a)))


def within_radius(
    latitude: Column,
    longitude: Column,
    from_latitude: float,
    from_longitude: float,
    radius_km: float,
) -> ColumnElement[bool]:
    degrees = radius_km / MIN_KM_PER_DEGREE
    return and_(
        # Lets the latitude index discard most rows before the exact check.
        latitude.between(from_latitude - degrees, from_latitude + degrees),
        distance_km(latitude, longitude, from_latitude, from_longitude) <= radius_km,
    )


def update_location(db: Session, user: User, data: LocationUpdate) -> User:
    profile = user.student_profile or user.ngo_profile
    if profile is None:
        raise ForbiddenError("Your account type cannot do this.", "wrong_role")
    profile.latitude = data.latitude
    profile.longitude = data.longitude
    profile.address = data.address
    db.commit()
    return user
