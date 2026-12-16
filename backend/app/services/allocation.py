"""Inventory moves for one allocation. Every change to portion counts for a claim goes
through here, inside the caller's transaction.

Each move is a single conditional UPDATE, so simultaneous requests cannot oversell: Postgres
checks the condition again after waiting for a competing transaction.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import ColumnElement, select, update
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.models import DistributionAllocation, Listing, User
from app.models.enums import AllocationStatus

Allocation = DistributionAllocation


def list_donor_allocations(db: Session, donor: User) -> Sequence[Allocation]:
    return db.scalars(
        select(Allocation)
        .join(Listing)
        .where(Listing.donor_id == donor.id)
        .order_by(Listing.created_at.desc(), Allocation.allocation_type.desc())
    ).all()


def reserve(db: Session, allocation_id: uuid.UUID, quantity: int) -> None:
    """available -> reserved"""
    moved = _move(
        db,
        allocation_id,
        quantity,
        (Allocation.available_quantity >= quantity)
        & (Allocation.status == AllocationStatus.ACTIVE),
        available_quantity=Allocation.available_quantity - quantity,
        reserved_quantity=Allocation.reserved_quantity + quantity,
    )
    if not moved:
        raise ConflictError("There are not enough portions left.", "insufficient_portions")


def restore(db: Session, allocation_id: uuid.UUID, quantity: int) -> None:
    """reserved -> available, for a claim cancelled in time"""
    _move_reserved(
        db,
        allocation_id,
        quantity,
        available_quantity=Allocation.available_quantity + quantity,
    )


def collect(db: Session, allocation_id: uuid.UUID, quantity: int) -> None:
    """reserved -> collected"""
    _move_reserved(
        db,
        allocation_id,
        quantity,
        collected_quantity=Allocation.collected_quantity + quantity,
    )


def _move_reserved(
    db: Session, allocation_id: uuid.UUID, quantity: int, **changes: ColumnElement[int]
) -> None:
    moved = _move(
        db,
        allocation_id,
        quantity,
        Allocation.reserved_quantity >= quantity,
        reserved_quantity=Allocation.reserved_quantity - quantity,
        **changes,
    )
    if not moved:
        raise ConflictError("These portions are no longer reserved.", "not_reserved")


def _move(
    db: Session,
    allocation_id: uuid.UUID,
    quantity: int,
    condition: ColumnElement[bool],
    **changes: ColumnElement[int],
) -> bool:
    if quantity <= 0:
        raise ValueError("quantity must be positive")
    statement = (
        update(Allocation)
        .where(Allocation.id == allocation_id, condition)
        .values(**changes)
        .returning(Allocation.id)
        .execution_options(synchronize_session="fetch")
    )
    return db.scalar(statement) is not None
