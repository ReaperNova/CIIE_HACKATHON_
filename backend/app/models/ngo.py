from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, UUIDPrimaryKey, coordinate_checks, enum_column
from app.models.enums import VerificationStatus

if TYPE_CHECKING:
    from app.models.user import User


class NGOProfile(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "ngo_profiles"
    __table_args__ = (CheckConstraint(coordinate_checks(), name="coordinates_valid"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    organisation_name: Mapped[str] = mapped_column(String(200))
    registration_number: Mapped[str] = mapped_column(String(100))
    verification_status: Mapped[VerificationStatus] = mapped_column(
        enum_column(VerificationStatus, "verification_status"),
        default=VerificationStatus.PENDING,
        server_default=VerificationStatus.PENDING.value,
    )
    authorised_representative: Mapped[str] = mapped_column(String(120))
    latitude: Mapped[float]
    longitude: Mapped[float]
    address: Mapped[str] = mapped_column(String(500))

    user: Mapped[User] = relationship(back_populates="ngo_profile")
