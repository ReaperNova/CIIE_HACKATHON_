import uuid

from fastapi import APIRouter, status

from app.api.deps import DB, CurrentUser
from app.schemas.notification import NotificationFeed
from app.services import notification as notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
def list_my_notifications(user: CurrentUser, db: DB) -> NotificationFeed:
    return notification_service.get_feed(db, user)


@router.patch("/read-all", status_code=status.HTTP_204_NO_CONTENT)
def mark_all_read(user: CurrentUser, db: DB) -> None:
    notification_service.mark_all_read(db, user)


@router.patch("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_read(notification_id: uuid.UUID, user: CurrentUser, db: DB) -> None:
    notification_service.mark_read(db, user, notification_id)
