from app.core.database import SessionLocal
from app.services.expiry import expire_due, remind_due


def sweep_expired() -> None:
    # Safe on several backend instances at once: each listing is locked before it is closed, and
    # the database keeps one reminder per person and listing.
    with SessionLocal() as db:
        expire_due(db)
        remind_due(db)
