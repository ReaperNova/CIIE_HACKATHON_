import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, UUIDPrimaryKey, enum_column
from app.models.enums import ClaimStatus
from app.models.listing import Listing
from app.models.user import User


class Claim(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "claims"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        Index(None, "claimer_id", "status"),
        Index(None, "allocation_id", "status"),
    )

    listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("listings.id"), index=True)
    allocation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("distribution_allocations.id"))
    claimer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    quantity: Mapped[int]
    # No default: students start at RESERVED, NGOs at REQUESTED.
    status: Mapped[ClaimStatus] = mapped_column(enum_column(ClaimStatus, "status"))
    pickup_code: Mapped[str | None] = mapped_column(String(12))
    claimed_at: Mapped[datetime] = mapped_column(server_default=func.now())
    collected_at: Mapped[datetime | None]
    # Unset when the whole donation was cancelled or closed.
    cancelled_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))

    listing: Mapped[Listing] = relationship()
    claimer: Mapped[User] = relationship(foreign_keys=claimer_id)
