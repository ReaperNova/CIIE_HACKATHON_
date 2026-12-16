from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DB, require_role
from app.models import User
from app.models.enums import UserRole
from app.schemas.location import LocationUpdate
from app.schemas.user import UserOut
from app.services import location as location_service

router = APIRouter(prefix="/location", tags=["location"])


@router.put("", response_model=UserOut)
def update_my_location(
    data: LocationUpdate,
    user: Annotated[User, Depends(require_role(UserRole.STUDENT, UserRole.NGO))],
    db: DB,
) -> User:
    return location_service.update_location(db, user, data)
