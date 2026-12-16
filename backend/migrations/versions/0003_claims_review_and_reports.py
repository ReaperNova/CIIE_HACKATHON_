"""admin review note, who cancelled a claim, and NGO request notifications

Revision ID: 0003
Revises: 0002

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHECK = op.f("ck_notifications_notification_type")
INDEX = "uq_notifications_dedupe"
COLUMNS = ["user_id", "listing_id", "notification_type"]
OLD_TYPES = [
    "NEW_FOOD_STUDENT",
    "NEW_FOOD_NGO",
    "RESERVATION_CONFIRMED",
    "NGO_ALLOCATION_ACCEPTED",
    "NGO_ALLOCATION_REJECTED",
    "DONATION_EXPIRED",
    "PICKUP_REMINDER",
    "COLLECTION_COMPLETED",
    "RESERVATION_CANCELLED",
    "STUDENT_ALLOCATION_RELEASED",
    "DONATION_CANCELLED",
]
OLD_REPEATABLE = [
    "RESERVATION_CONFIRMED",
    "RESERVATION_CANCELLED",
    "NGO_ALLOCATION_ACCEPTED",
    "NGO_ALLOCATION_REJECTED",
    "COLLECTION_COMPLETED",
]
NEW_TYPE = "NGO_REQUEST_RECEIVED"


def _set_types(types: list[str], repeatable: list[str]) -> None:
    op.drop_constraint(CHECK, "notifications", type_="check")
    op.create_check_constraint(
        CHECK, "notifications", sa.column("notification_type", sa.String).in_(types)
    )
    op.drop_index(INDEX, table_name="notifications")
    names = ", ".join(f"'{name}'" for name in repeatable)
    op.create_index(
        INDEX,
        "notifications",
        COLUMNS,
        unique=True,
        postgresql_where=sa.text(f"notification_type NOT IN ({names})"),
    )


def upgrade() -> None:
    op.add_column("listings", sa.Column("ai_review_note", sa.Text(), nullable=True))
    op.add_column("claims", sa.Column("cancelled_by_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_claims_cancelled_by_id_users"), "claims", "users", ["cancelled_by_id"], ["id"]
    )
    _set_types([*OLD_TYPES, NEW_TYPE], [*OLD_REPEATABLE, NEW_TYPE])


def downgrade() -> None:
    """Removes the NGO request notifications, which the old schema cannot hold."""
    op.execute(f"DELETE FROM notifications WHERE notification_type = '{NEW_TYPE}'")
    _set_types(OLD_TYPES, OLD_REPEATABLE)
    op.drop_constraint(op.f("fk_claims_cancelled_by_id_users"), "claims", type_="foreignkey")
    op.drop_column("claims", "cancelled_by_id")
    op.drop_column("listings", "ai_review_note")
