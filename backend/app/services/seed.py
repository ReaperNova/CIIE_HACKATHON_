from pydantic import TypeAdapter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import User
from app.models.enums import UserRole
from app.schemas.auth import Email, Password


def ensure_admin(db: Session, email: str, password: str) -> bool:
    """Create the admin if missing. Returns False when it already exists, unchanged."""
    email = TypeAdapter(Email).validate_python(email)
    TypeAdapter(Password).validate_python(password)
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        if existing.role is not UserRole.ADMIN:
            raise ValueError("ADMIN_EMAIL already belongs to an account that is not an admin")
        return False
    db.add(
        User(
            name="Administrator",
            email=email,
            password_hash=hash_password(password),
            role=UserRole.ADMIN,
        )
    )
    db.commit()
    return True
