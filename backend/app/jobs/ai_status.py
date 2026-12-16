from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.services.ai_integration import create_ai_client, create_fallback, process_pending_listings

# Any fixed number works, as long as no other job uses it.
_LOCK_ID = 7_301


def poll_ai_status() -> None:
    with SessionLocal() as lock_session:
        # Held until this block ends, so two backend instances never submit the same listing.
        if not lock_session.scalar(select(func.pg_try_advisory_xact_lock(_LOCK_ID))):
            return
        with SessionLocal() as db:
            settings = get_settings()
            process_pending_listings(db, create_ai_client(settings), create_fallback(settings))
