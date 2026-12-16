import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import NotFoundError
from app.models import NGOProfile
from app.models.enums import VerificationStatus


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
