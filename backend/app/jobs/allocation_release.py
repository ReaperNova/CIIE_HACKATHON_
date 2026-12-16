from app.core.database import SessionLocal
from app.services.transfer import release_due


def release_allocations() -> None:
    # Safe on several backend instances at once: each release locks its listing first.
    with SessionLocal() as db:
        release_due(db)
