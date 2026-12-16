import uuid

from sqlalchemy import ForeignKey, Index, String, Text, false, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAt, UUIDPrimaryKey, enum_column
from app.models.enums import NotificationType

# These describe one claim, and a listing can have many, so each event gets its own row.
# Every other type is sent at most once per user and listing.
REPEATABLE_TYPES = (
    NotificationType.RESERVATION_CONFIRMED,
    NotificationType.RESERVATION_CANCELLED,
    NotificationType.NGO_REQUEST_RECEIVED,
    NotificationType.NGO_ALLOCATION_ACCEPTED,
    NotificationType.NGO_ALLOCATION_REJECTED,
    NotificationType.COLLECTION_COMPLETED,
)
_REPEATABLE_SQL = ", ".join(f"'{kind.value}'" for kind in REPEATABLE_TYPES)


class Notification(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index(None, "user_id", "is_read", "created_at"),
        Index(
            "uq_notifications_dedupe",
            "user_id",
            "listing_id",
            "notification_type",
            unique=True,
            postgresql_where=text(f"notification_type NOT IN ({_REPEATABLE_SQL})"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    listing_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("listings.id"))
    notification_type: Mapped[NotificationType] = mapped_column(
        enum_column(NotificationType, "notification_type")
    )
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    is_read: Mapped[bool] = mapped_column(default=False, server_default=false())
