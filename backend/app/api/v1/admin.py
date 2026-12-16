import uuid
from collections.abc import Sequence

from fastapi import APIRouter, Depends

from app.api.deps import DB, require_role
from app.models import NGOProfile
from app.models.enums import AbuseReportStatus, UserRole
from app.schemas.admin import (
    AdminListingOut,
    AdminUserOut,
    ListingReview,
    NGODecision,
    NGOReviewOut,
    ReportDecision,
    ReportOut,
    UserStatusUpdate,
)
from app.services import admin as admin_service
from app.services import approval as approval_service
from app.services import report as report_service

router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_role(UserRole.ADMIN))]
)


@router.get("/ngos/pending", response_model=list[NGOReviewOut])
def list_pending_ngos(db: DB) -> Sequence[NGOProfile]:
    return admin_service.list_pending_ngos(db)


@router.patch("/ngos/{profile_id}/verify", response_model=NGOReviewOut)
def decide_ngo(profile_id: uuid.UUID, data: NGODecision, db: DB) -> NGOProfile:
    return admin_service.decide_ngo(db, profile_id, data.status)


@router.get("/listings")
def list_listings(db: DB) -> list[AdminListingOut]:
    return [AdminListingOut.of(listing) for listing in admin_service.list_recent_listings(db)]


@router.get("/listings/review")
def list_for_review(db: DB) -> list[AdminListingOut]:
    return [AdminListingOut.of(listing) for listing in approval_service.list_for_review(db)]


@router.patch("/listings/{listing_id}/review")
def review_listing(listing_id: uuid.UUID, data: ListingReview, db: DB) -> AdminListingOut:
    return AdminListingOut.of(
        approval_service.review_listing(db, listing_id, data.status, data.reason)
    )


@router.get("/users")
def list_users(db: DB, search: str = "") -> list[AdminUserOut]:
    return admin_service.list_users(db, search.strip())


@router.patch("/users/{user_id}/status", status_code=204)
def set_user_status(user_id: uuid.UUID, data: UserStatusUpdate, db: DB) -> None:
    admin_service.set_user_status(db, user_id, data.status)


@router.get("/reports")
def list_reports(db: DB, status: AbuseReportStatus = AbuseReportStatus.OPEN) -> list[ReportOut]:
    return [ReportOut.of(report) for report in report_service.list_reports(db, status)]


@router.patch("/reports/{report_id}")
def decide_report(report_id: uuid.UUID, data: ReportDecision, db: DB) -> ReportOut:
    return ReportOut.of(report_service.decide_report(db, report_id, data.status))
