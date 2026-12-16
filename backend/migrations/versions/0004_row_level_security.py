"""row level security on every table

Supabase serves the public schema over its own web API. Without this, anyone with the project's
public key could read these tables there. The backend connects as the owner of the tables, so
it is not affected.

Revision ID: 0004
Revises: 0003

"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = [
    "abuse_reports",
    "alembic_version",
    "claims",
    "distribution_allocations",
    "donor_profiles",
    "listings",
    "ngo_profiles",
    "notifications",
    "student_profiles",
    "users",
]


def upgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
