from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect, text

from app.core.database import engine
from app.models import Base

CORE_TABLES = {
    "users",
    "donor_profiles",
    "student_profiles",
    "ngo_profiles",
    "listings",
    "distribution_allocations",
    "claims",
    "notifications",
    "abuse_reports",
}


def table_names() -> set[str]:
    return set(inspect(engine).get_table_names()) - {"alembic_version"}


def test_migration_runs_up_and_down(migrated: None, alembic_config: Config) -> None:
    assert table_names() == CORE_TABLES
    command.downgrade(alembic_config, "base")
    assert table_names() == set()
    command.upgrade(alembic_config, "head")
    assert table_names() == CORE_TABLES


def test_models_and_migrations_agree(migrated: None) -> None:
    with engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []


def test_timestamps_are_timezone_aware(migrated: None) -> None:
    inspector = inspect(engine)
    for table in CORE_TABLES:
        for column in inspector.get_columns(table):
            if str(column["type"]).startswith("TIMESTAMP"):
                assert column["type"].timezone, f"{table}.{column['name']}"


def test_every_table_is_closed_to_the_supabase_web_api(migrated: None) -> None:
    query = "SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace"
    with engine.connect() as connection:
        tables = connection.scalars(text(f"{query} AND relkind = 'r' AND NOT relrowsecurity"))
        assert tables.all() == []
