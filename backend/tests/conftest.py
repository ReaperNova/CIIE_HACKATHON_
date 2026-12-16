import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parent.parent

test_url = (
    os.environ.get("TEST_DATABASE_URL")
    or dotenv_values(BACKEND_DIR / ".env").get("TEST_DATABASE_URL")
    or "postgresql://localhost/secondserve_test"
)
# The suite drops every table, so never let it near a real database.
if not (make_url(test_url).database or "").endswith("_test"):
    raise RuntimeError("TEST_DATABASE_URL must name a database ending in _test")

# Must be set before anything from app is imported.
os.environ["DATABASE_URL"] = test_url
os.environ["JWT_SECRET"] = "test-only-secret-that-is-long-enough-000"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.database import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.models.enums import UserRole  # noqa: E402
from app.services.storage import get_storage  # noqa: E402
from tests.factories import FakeStorage, bearer, make_user  # noqa: E402


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return config


@pytest.fixture(scope="session")
def migrated(alembic_config: Config) -> Iterator[None]:
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    yield


@pytest.fixture
def db(migrated: None) -> Iterator[Session]:
    """A session whose work, commits included, is rolled back after each test."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture
def storage() -> FakeStorage:
    return FakeStorage()


@pytest.fixture
def client(db: Session, storage: FakeStorage) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_storage] = lambda: storage
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def donor(db: Session) -> User:
    return make_user(db, UserRole.DONOR)


@pytest.fixture
def donor_client(client: TestClient, donor: User) -> TestClient:
    client.headers.update(bearer(donor))
    return client
