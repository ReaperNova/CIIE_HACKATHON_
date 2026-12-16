import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ForbiddenError, UnauthorizedError
from app.core.security import (
    InvalidTokenError,
    TokenType,
    create_token,
    hash_password,
    read_token,
    verify_password,
)
from app.models import DonorProfile, NGOProfile, StudentProfile, User
from app.models.enums import AccountStatus, UserRole
from app.schemas.auth import (
    DonorRegistration,
    NGORegistration,
    StudentRegistration,
    TokenPair,
)


def issue_tokens(user: User) -> TokenPair:
    return TokenPair(
        access_token=create_token(user.id, user.role, TokenType.ACCESS),
        refresh_token=create_token(user.id, user.role, TokenType.REFRESH),
    )


def register(db: Session, data: DonorRegistration | StudentRegistration | NGORegistration) -> User:
    """Create the user and its role profile in one transaction."""
    user = User(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password),
        role=data.role,
    )
    match data:
        case DonorRegistration():
            user.donor_profile = DonorProfile(
                organisation_name=data.organisation_name,
                contact_information=data.contact_information,
            )
        case StudentRegistration():
            user.student_profile = StudentProfile(
                college_name=data.college_name,
                latitude=data.latitude,
                longitude=data.longitude,
                address=data.address,
            )
        case NGORegistration():
            user.ngo_profile = NGOProfile(
                organisation_name=data.organisation_name,
                registration_number=data.registration_number,
                authorised_representative=data.authorised_representative,
                latitude=data.latitude,
                longitude=data.longitude,
                address=data.address,
            )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if "uq_users_email" not in str(error.orig):
            raise
        raise ConflictError("An account with this email already exists.", "email_taken") from error
    return user


def login(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(password, user.password_hash if user else None) or user is None:
        raise UnauthorizedError("Incorrect email or password.", "invalid_credentials")
    _require_active(user)
    return user


def authenticate(db: Session, token: str, token_type: TokenType) -> User:
    """Load the token's user from the database, so role and status are always current."""
    try:
        user_id: uuid.UUID = read_token(token, token_type)
    except InvalidTokenError as error:
        raise UnauthorizedError("Please log in again.", "invalid_token") from error
    user = db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("Please log in again.", "invalid_token")
    _require_active(user)
    return user


def require_role(user: User, allowed: tuple[UserRole, ...]) -> None:
    if user.role not in allowed:
        raise ForbiddenError("Your account type cannot do this.", "wrong_role")


def _require_active(user: User) -> None:
    if user.account_status is not AccountStatus.ACTIVE:
        raise ForbiddenError("This account is suspended.", "account_suspended")
