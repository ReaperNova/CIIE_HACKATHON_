"""Misuse reports. A report never suspends anyone by itself: an admin decides."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ConflictError, NotFoundError
from app.models import AbuseReport, Listing, User
from app.models.enums import AbuseReportStatus
from app.services.claim import get_party_claim
from app.services.discovery import get_visible_listing

_WITH_PEOPLE = (
    joinedload(AbuseReport.reported_user),
    joinedload(AbuseReport.reporter),
    joinedload(AbuseReport.listing),
)


def report_claim(db: Session, reporter: User, claim_id: uuid.UUID, reason: str) -> None:
    """Report the other side of a reservation."""
    claim = get_party_claim(db, reporter, claim_id)
    is_claimer = claim.claimer_id == reporter.id
    reported_id = claim.listing.donor_id if is_claimer else claim.claimer_id
    _create(db, reporter, reported_id, claim.listing_id, reason)


def report_listing(db: Session, reporter: User, listing_id: uuid.UUID, reason: str) -> None:
    """Report the donor of food that the receiver can see."""
    get_visible_listing(db, reporter, listing_id)
    _create(db, reporter, db.get_one(Listing, listing_id).donor_id, listing_id, reason)


def list_reports(db: Session, status: AbuseReportStatus) -> Sequence[AbuseReport]:
    return db.scalars(
        select(AbuseReport)
        .where(AbuseReport.status == status)
        .options(*_WITH_PEOPLE)
        .order_by(AbuseReport.created_at.desc())
        .limit(100)
    ).all()


def decide_report(db: Session, report_id: uuid.UUID, status: AbuseReportStatus) -> AbuseReport:
    report = db.get(AbuseReport, report_id)
    if report is None:
        raise NotFoundError("We could not find this report.")
    report.status = status
    db.commit()
    return report


def _create(
    db: Session, reporter: User, reported_id: uuid.UUID, listing_id: uuid.UUID, reason: str
) -> None:
    already_open = select(AbuseReport.id).where(
        AbuseReport.reporter_id == reporter.id,
        AbuseReport.reported_user_id == reported_id,
        AbuseReport.listing_id == listing_id,
        AbuseReport.status == AbuseReportStatus.OPEN,
    )
    if db.scalar(already_open.limit(1)):
        raise ConflictError(
            "You have already reported this. An admin will look at it.", "already_reported"
        )
    db.add(
        AbuseReport(
            reporter_id=reporter.id,
            reported_user_id=reported_id,
            listing_id=listing_id,
            reason=reason,
        )
    )
    db.commit()
