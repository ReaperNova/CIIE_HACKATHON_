import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPrimaryKey, coordinate_checks


class StudentProfile(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "student_profiles"
    __table_args__ = (CheckConstraint(coordinate_checks(), name="coordinates_valid"),)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    college_name: Mapped[str] = mapped_column(String(200))
    latitude: Mapped[float]
    longitude: Mapped[float]
    address: Mapped[str] = mapped_column(String(500))
