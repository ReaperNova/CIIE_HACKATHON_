from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import UnauthorizedError
from app.core.security import TokenType
from app.models import User
from app.models.enums import UserRole
from app.services import auth as auth_service

DB = Annotated[Session, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> User:
    if credentials is None:
        raise UnauthorizedError("Please log in.", "not_authenticated")
    return auth_service.authenticate(db, credentials.credentials, TokenType.ACCESS)


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*allowed: UserRole) -> Callable[[User], User]:
    """Dependency that admits only users whose database role is in `allowed`."""

    def dependency(user: CurrentUser) -> User:
        auth_service.require_role(user, allowed)
        return user

    return dependency
