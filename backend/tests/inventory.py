"""Helpers for tests that follow portions or run requests at the same moment."""

import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.database import engine
from app.models import DistributionAllocation, Listing
from app.models.enums import AllocationType


def side(db: Session, listing: Listing, channel: AllocationType) -> DistributionAllocation:
    db.refresh(listing, ["allocations"])
    allocation = next(a for a in listing.allocations if a.allocation_type is channel)
    db.refresh(allocation)
    return allocation


def counts(db: Session, listing: Listing, channel: AllocationType) -> tuple[int, int, int, int]:
    """(allocated, available, reserved, collected)"""
    row = side(db, listing, channel)
    return (
        row.allocated_quantity,
        row.available_quantity,
        row.reserved_quantity,
        row.collected_quantity,
    )


def closing_in(minutes: float) -> dict:
    now = datetime.now(UTC)
    return {
        "prepared_at": now - timedelta(hours=5),
        "pickup_deadline": now + timedelta(minutes=minutes),
    }


def run_together(*actions: Callable[[Session], object]) -> list[object]:
    """Run each action in its own thread and transaction, started at the same moment."""
    barrier = threading.Barrier(len(actions))
    results: list[object] = [None] * len(actions)

    def run(index: int, action: Callable[[Session], object]) -> None:
        with Session(engine) as session:
            barrier.wait()
            try:
                action(session)
                session.commit()
                results[index] = "ok"
            except Exception as error:
                session.rollback()
                results[index] = error

    threads = [threading.Thread(target=run, args=item) for item in enumerate(actions)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)
    return results
