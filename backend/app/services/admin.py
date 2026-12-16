import uuid
from collections.abc import Sequence

from sqlalchemy import ColumnElement, ScalarSelect, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.errors import ConflictError, NotFoundError
from app.models import AbuseReport, Claim, DonorProfile, Listing, NGOProfile, User
from app.models.enums import (
    AbuseReportStatus,
    AccountStatus,
    ClaimStatus,
    UserRole,
    VerificationStatus,
)
from app.schemas.admin import AdminUserOut

PAGE_SIZE = 100


def list_pending_ngos(db: Session) -> Sequence[NGOProfile]:
    """Longest waiting first."""
    return db.scalars(
        select(NGOProfile)
        .where(NGOProfile.verification_status == VerificationStatus.PENDING)
        .options(joinedload(NGOProfile.user))
        .order_by(NGOProfile.created_at)
    ).all()


def decide_ngo(db: Session, profile_id: uuid.UUID, status: VerificationStatus) -> NGOProfile:
    """Verify or reject an NGO. An admin can change an earlier decision."""
    profile = db.get(NGOProfile, profile_id)
    if profile is None:
        raise NotFoundError("We could not find this organisation.")
    profile.verification_status = status
    db.commit()
    return profile


def list_recent_listings(db: Session) -> Sequence[Listing]:
    return db.scalars(
        select(Listing)
        .options(
            joinedload(Listing.donor).joinedload(User.donor_profile),
            selectinload(Listing.allocations),
        )
        .order_by(Listing.created_at.desc())
        .limit(PAGE_SIZE)
    ).all()


def list_users(db: Session, search: str) -> list[AdminUserOut]:
    """The newest users whose name, email or organisation contains the search text."""

    def count_claims(value: ColumnElement, *conditions: ColumnElement[bool]) -> ScalarSelect:
        return (
            select(func.coalesce(value, 0))
            .where(Claim.claimer_id == User.id, *conditions)
            .correlate(User)
            .scalar_subquery()
        )

    organisation = func.coalesce(DonorProfile.organisation_name, NGOProfile.organisation_name)
    held = Claim.status.in_([ClaimStatus.RESERVED, ClaimStatus.COLLECTED])
    open_reports = (
        select(func.count())
        .where(
            AbuseReport.reported_user_id == User.id, AbuseReport.status == AbuseReportStatus.OPEN
        )
        .correlate(User)
        .scalar_subquery()
    )
    query = (
        select(
            User.id,
            User.name,
            User.email,
            User.role,
            User.account_status,
            User.created_at,
            organisation.label("organisation"),
            count_claims(func.sum(Claim.quantity), held).label("portions_claimed"),
            count_claims(func.count(), Claim.status == ClaimStatus.EXPIRED).label("not_collected"),
            # Only the person's own cancellations, not the donor's.
            count_claims(func.count(), Claim.cancelled_by_id == User.id).label("cancelled"),
            open_reports.label("open_reports"),
        )
        .outerjoin(DonorProfile, DonorProfile.user_id == User.id)
        .outerjoin(NGOProfile, NGOProfile.user_id == User.id)
        .order_by(User.created_at.desc(), User.id)
        .limit(PAGE_SIZE)
    )
    if search:
        query = query.where(
            or_(
                *(
                    column.icontains(search, autoescape=True)
                    for column in (User.name, User.email, organisation)
                )
            )
        )
    return [AdminUserOut.model_validate(row) for row in db.execute(query)]


def set_user_status(db: Session, user_id: uuid.UUID, status: AccountStatus) -> None:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("We could not find this user.")
    if user.role is UserRole.ADMIN:
        raise ConflictError("Admin accounts cannot be suspended here.", "admin_account")
    user.account_status = status
    db.commit()
