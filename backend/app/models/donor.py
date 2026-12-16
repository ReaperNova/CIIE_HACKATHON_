import uuid

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPrimaryKey


class DonorProfile(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "donor_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    organisation_name: Mapped[str] = mapped_column(String(200))
    contact_information: Mapped[str] = mapped_column(String(200))
