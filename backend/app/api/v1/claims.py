import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import DB, require_role
from app.models import User
from app.models.enums import UserRole
from app.schemas.claim import ClaimCreate, CollectIn, IncomingClaimOut, MyClaimOut, ReportIn
from app.services import claim as claim_service
from app.services import report as report_service

router = APIRouter(prefix="/claims", tags=["claims"])

Donor = Annotated[User, Depends(require_role(UserRole.DONOR))]
Receiver = Annotated[User, Depends(require_role(UserRole.STUDENT, UserRole.NGO))]
DonorOrReceiver = Annotated[
    User, Depends(require_role(UserRole.DONOR, UserRole.STUDENT, UserRole.NGO))
]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_claim(data: ClaimCreate, receiver: Receiver, db: DB) -> MyClaimOut:
    return MyClaimOut.of(claim_service.create_claim(db, receiver, data.listing_id, data.quantity))


@router.get("/my")
def list_my_claims(receiver: Receiver, db: DB) -> list[MyClaimOut]:
    return [MyClaimOut.of(claim) for claim in claim_service.list_my_claims(db, receiver)]


@router.get("/incoming")
def list_incoming_claims(donor: Donor, db: DB) -> list[IncomingClaimOut]:
    return [IncomingClaimOut.of(claim) for claim in claim_service.list_incoming_claims(db, donor)]


@router.post("/{claim_id}/accept")
def accept_request(claim_id: uuid.UUID, donor: Donor, db: DB) -> IncomingClaimOut:
    return IncomingClaimOut.of(claim_service.accept_request(db, donor, claim_id))


@router.post("/{claim_id}/reject")
def reject_request(claim_id: uuid.UUID, donor: Donor, db: DB) -> IncomingClaimOut:
    return IncomingClaimOut.of(claim_service.reject_request(db, donor, claim_id))


@router.post("/{claim_id}/cancel")
def cancel_claim(
    claim_id: uuid.UUID, user: DonorOrReceiver, db: DB
) -> MyClaimOut | IncomingClaimOut:
    claim = claim_service.cancel_claim(db, user, claim_id)
    return IncomingClaimOut.of(claim) if user.role is UserRole.DONOR else MyClaimOut.of(claim)


@router.post("/{claim_id}/collect")
def collect_claim(claim_id: uuid.UUID, data: CollectIn, donor: Donor, db: DB) -> IncomingClaimOut:
    return IncomingClaimOut.of(claim_service.collect_claim(db, donor, claim_id, data.pickup_code))


@router.post("/{claim_id}/report", status_code=status.HTTP_204_NO_CONTENT)
def report_claim(claim_id: uuid.UUID, data: ReportIn, user: DonorOrReceiver, db: DB) -> None:
    report_service.report_claim(db, user, claim_id, data.reason)
