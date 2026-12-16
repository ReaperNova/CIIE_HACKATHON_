import uuid

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, UUIDPrimaryKey, enum_column
from app.models.enums import AbuseReportStatus
from app.models.listing import Listing
from app.models.user import User


class AbuseReport(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "abuse_reports"

    reported_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    reporter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    listing_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("listings.id"))
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[AbuseReportStatus] = mapped_column(
        enum_column(AbuseReportStatus, "status"),
        default=AbuseReportStatus.OPEN,
        server_default=AbuseReportStatus.OPEN.value,
    )

    reported_user: Mapped[User] = relationship(foreign_keys=reported_user_id)
    reporter: Mapped[User] = relationship(foreign_keys=reporter_id)
    listing: Mapped[Listing | None] = relationship()
