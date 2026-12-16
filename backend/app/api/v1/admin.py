import uuid
from collections.abc import Sequence

from fastapi import APIRouter, Depends

from app.api.deps import DB, require_role
from app.models import NGOProfile
from app.models.enums import UserRole
from app.schemas.admin import NGODecision, NGOReviewOut
from app.services import admin as admin_service

router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_role(UserRole.ADMIN))]
)


@router.get("/ngos/pending", response_model=list[NGOReviewOut])
def list_pending_ngos(db: DB) -> Sequence[NGOProfile]:
    return admin_service.list_pending_ngos(db)


@router.patch("/ngos/{profile_id}/verify", response_model=NGOReviewOut)
def decide_ngo(profile_id: uuid.UUID, data: NGODecision, db: DB) -> NGOProfile:
    return admin_service.decide_ngo(db, profile_id, data.status)
