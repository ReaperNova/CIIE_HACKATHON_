import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import NotificationType


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    listing_id: uuid.UUID | None
    notification_type: NotificationType
    title: str
    message: str
    is_read: bool
    created_at: datetime


class NotificationFeed(BaseModel):
    unread_count: int
    poll_seconds: int
    notifications: list[NotificationOut]
