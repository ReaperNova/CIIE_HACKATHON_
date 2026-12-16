"""allow repeated claim notifications

Revision ID: 0002
Revises: 0001

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NAME = "uq_notifications_dedupe"
COLUMNS = ["user_id", "listing_id", "notification_type"]


def upgrade() -> None:
    op.drop_index(NAME, table_name="notifications")
    op.create_index(
        NAME,
        "notifications",
        COLUMNS,
        unique=True,
        postgresql_where=sa.text(
            "notification_type NOT IN ('RESERVATION_CONFIRMED', 'RESERVATION_CANCELLED', "
            "'NGO_ALLOCATION_ACCEPTED', 'NGO_ALLOCATION_REJECTED', 'COLLECTION_COMPLETED')"
        ),
    )


def downgrade() -> None:
    """Fails if repeated notifications already exist. Delete them first."""
    op.drop_index(NAME, table_name="notifications")
    op.create_index(NAME, "notifications", COLUMNS, unique=True)
