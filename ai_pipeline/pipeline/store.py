"""Submissions in the database. The table is also the work queue, so a restart loses nothing."""

import hashlib
import time
import uuid

from sqlalchemy import Engine, Float, String, Text, create_engine, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from pipeline.schemas import Status, SubmissionIn

SCHEMA = "ai_pipeline"


class Base(DeclarativeBase):
    pass


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Identifies identical requests, so a retried POST does not start a second check.
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True)
    payload: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default=Status.PENDING, index=True)
    reason: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(default=0)
    # Unix times
    next_attempt_at: Mapped[float] = mapped_column(Float, default=time.time)
    created_at: Mapped[float] = mapped_column(Float, default=time.time)


class Store:
    def __init__(self, database_url: str) -> None:
        self._engine = _create_engine(database_url)
        Base.metadata.create_all(self._engine)

    def add(self, data: SubmissionIn) -> Submission:
        payload = data.model_dump_json()
        fingerprint = hashlib.sha256(payload.encode()).hexdigest()
        same = select(Submission).where(Submission.fingerprint == fingerprint)
        with self._session() as session:
            if existing := session.scalar(same):
                return existing
            submission = Submission(fingerprint=fingerprint, payload=payload)
            session.add(submission)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                return session.scalars(same).one()
            return submission

    def get(self, submission_id: uuid.UUID) -> Submission | None:
        with self._session() as session:
            return session.get(Submission, submission_id)

    def claim_next(self, lease_seconds: float) -> Submission | None:
        """Take one due submission. If this process dies, it becomes due again after the lease."""
        now = time.time()
        due = (
            select(Submission)
            .where(Submission.status == Status.PENDING, Submission.next_attempt_at <= now)
            .order_by(Submission.next_attempt_at)
            .limit(1)
        )
        with self._session() as session:
            # Another worker may take the row between the two statements, so look again.
            while submission := session.scalar(due):
                taken = session.execute(
                    update(Submission)
                    .where(
                        Submission.id == submission.id,
                        Submission.attempts == submission.attempts,
                        Submission.status == Status.PENDING,
                    )
                    .values(attempts=submission.attempts + 1, next_attempt_at=now + lease_seconds)
                    .execution_options(synchronize_session=False)
                )
                session.commit()
                session.refresh(submission)
                if taken.rowcount == 1:
                    return submission
        return None

    def finish(self, submission_id: uuid.UUID, status: Status, reason: str) -> None:
        self._update(submission_id, status=status, reason=reason)

    def retry_later(self, submission_id: uuid.UUID, delay_seconds: float) -> None:
        self._update(submission_id, next_attempt_at=time.time() + delay_seconds)

    def ping(self) -> None:
        with self._session() as session:
            session.execute(text("SELECT 1"))

    def close(self) -> None:
        self._engine.dispose()

    def _update(self, submission_id: uuid.UUID, **values: object) -> None:
        with self._session() as session:
            session.execute(
                update(Submission)
                .where(Submission.id == submission_id, Submission.status == Status.PENDING)
                .values(**values)
            )
            session.commit()

    def _session(self) -> Session:
        return Session(self._engine, expire_on_commit=False)


def _create_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        engine = create_engine(url)
        return engine.execution_options(schema_translate_map={SCHEMA: None})
    # Accept the plain URLs that Supabase and Render hand out.
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url.removeprefix(prefix)
    # Supabase's connection pooler does not support prepared statements.
    engine = create_engine(url, pool_pre_ping=True, connect_args={"prepare_threshold": None})
    # Its own schema keeps this table apart from the backend's, even in a shared database.
    with engine.begin() as connection:
        connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
    return engine
