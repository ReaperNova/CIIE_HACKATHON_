from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DB, require_role
from app.models import DistributionAllocation, User
from app.models.enums import UserRole
from app.schemas.listing import DonorAllocationOut
from app.services import allocation as allocation_service

router = APIRouter(prefix="/allocations", tags=["allocations"])


@router.get("", response_model=list[DonorAllocationOut])
def list_my_allocations(
    donor: Annotated[User, Depends(require_role(UserRole.DONOR))], db: DB
) -> Sequence[DistributionAllocation]:
    return allocation_service.list_donor_allocations(db, donor)
