from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPrimaryKey, enum_column
from app.models.enums import AllocationStatus, AllocationType

if TYPE_CHECKING:
    from app.models.listing import Listing


class DistributionAllocation(UUIDPrimaryKey, Base):
    """Inventory for one channel of a listing. The database enforces the invariants."""

    __tablename__ = "distribution_allocations"
    __table_args__ = (
        UniqueConstraint("listing_id", "allocation_type"),
        CheckConstraint(
            "allocated_quantity >= 0 AND available_quantity >= 0 "
            "AND reserved_quantity >= 0 AND collected_quantity >= 0",
            name="quantities_not_negative",
        ),
        CheckConstraint(
            "available_quantity + reserved_quantity + collected_quantity <= allocated_quantity",
            name="quantities_within_allocated",
        ),
    )

    listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("listings.id"))
    allocation_type: Mapped[AllocationType] = mapped_column(
        enum_column(AllocationType, "allocation_type")
    )
    allocated_quantity: Mapped[int]
    available_quantity: Mapped[int]
    reserved_quantity: Mapped[int] = mapped_column(default=0, server_default="0")
    collected_quantity: Mapped[int] = mapped_column(default=0, server_default="0")
    status: Mapped[AllocationStatus] = mapped_column(
        enum_column(AllocationStatus, "status"),
        default=AllocationStatus.ACTIVE,
        server_default=AllocationStatus.ACTIVE.value,
    )

    listing: Mapped[Listing] = relationship(back_populates="allocations")
