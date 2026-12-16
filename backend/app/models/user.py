from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, UpdatedAt, UUIDPrimaryKey, enum_column
from app.models.donor import DonorProfile
from app.models.enums import AccountStatus, UserRole
from app.models.ngo import NGOProfile
from app.models.student import StudentProfile


class User(UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "users"

    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(enum_column(UserRole, "role"))
    account_status: Mapped[AccountStatus] = mapped_column(
        enum_column(AccountStatus, "account_status"),
        default=AccountStatus.ACTIVE,
        server_default=AccountStatus.ACTIVE.value,
    )

    # Exactly one of these is set, matching the role. Admins have none.
    donor_profile: Mapped[DonorProfile | None] = relationship()
    student_profile: Mapped[StudentProfile | None] = relationship()
    ngo_profile: Mapped[NGOProfile | None] = relationship(back_populates="user")
