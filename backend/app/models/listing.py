import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.allocation import DistributionAllocation
from app.models.base import (
    Base,
    CreatedAt,
    UpdatedAt,
    UUIDPrimaryKey,
    coordinate_checks,
    enum_column,
)
from app.models.enums import AIApprovalStatus, ListingStatus
from app.models.user import User


class Listing(UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "listings"
    __table_args__ = (
        CheckConstraint(coordinate_checks(), name="coordinates_valid"),
        CheckConstraint("prepared_at < pickup_deadline", name="prepared_before_deadline"),
        CheckConstraint("total_quantity > 0", name="total_quantity_positive"),
        Index(None, "status", "pickup_deadline"),
        Index(None, "latitude", "longitude"),
    )

    donor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    food_name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str] = mapped_column(Text)
    prepared_at: Mapped[datetime]
    pickup_deadline: Mapped[datetime]
    pickup_address: Mapped[str] = mapped_column(String(500))
    pickup_instructions: Mapped[str] = mapped_column(Text)
    latitude: Mapped[float]
    longitude: Mapped[float]
    total_quantity: Mapped[int]
    status: Mapped[ListingStatus] = mapped_column(
        enum_column(ListingStatus, "status"),
        default=ListingStatus.PENDING_AI,
        server_default=ListingStatus.PENDING_AI.value,
    )
    ai_approval_status: Mapped[AIApprovalStatus] = mapped_column(
        enum_column(AIApprovalStatus, "ai_approval_status"),
        default=AIApprovalStatus.PENDING,
        server_default=AIApprovalStatus.PENDING.value,
    )
    ai_submission_id: Mapped[str | None] = mapped_column(String(200))
    ai_rejection_reason: Mapped[str | None] = mapped_column(Text)
    # What the automated check told the admin who has to decide.
    ai_review_note: Mapped[str | None] = mapped_column(Text)

    donor: Mapped[User] = relationship()
    allocations: Mapped[list[DistributionAllocation]] = relationship(
        back_populates="listing", order_by=DistributionAllocation.allocation_type.desc()
    )
