from fastapi import APIRouter, status

from app.api.deps import DB, CurrentUser
from app.core.security import TokenType
from app.models import User
from app.schemas.auth import AuthResponse, LoginRequest, RefreshRequest, Registration, TokenPair
from app.schemas.user import UserOut
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _auth_response(user: User) -> AuthResponse:
    tokens = auth_service.issue_tokens(user)
    return AuthResponse(**tokens.model_dump(), user=UserOut.model_validate(user))


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(data: Registration, db: DB) -> AuthResponse:
    return _auth_response(auth_service.register(db, data))


@router.post("/login")
def login(data: LoginRequest, db: DB) -> AuthResponse:
    return _auth_response(auth_service.login(db, data.email, data.password))


@router.post("/refresh")
def refresh(data: RefreshRequest, db: DB) -> TokenPair:
    user = auth_service.authenticate(db, data.refresh_token, TokenType.REFRESH)
    return auth_service.issue_tokens(user)


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
