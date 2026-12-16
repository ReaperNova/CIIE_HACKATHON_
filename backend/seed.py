"""Create the first admin from ADMIN_EMAIL and ADMIN_PASSWORD. Safe to run again."""

import sys

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.services.seed import ensure_admin


def main() -> None:
    settings = get_settings()
    password = settings.admin_password.get_secret_value()
    if not settings.admin_email or not password:
        sys.exit("Set ADMIN_EMAIL and ADMIN_PASSWORD first.")
    with SessionLocal() as db:
        created = ensure_admin(db, settings.admin_email, password)
    print("Admin created." if created else "Admin already exists, nothing changed.")


if __name__ == "__main__":
    main()
