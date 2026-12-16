"""Background threads that check submissions."""

import logging
import threading

from pipeline.config import Settings
from pipeline.decision import decide, details_concerns
from pipeline.photo_check import PermanentError, PhotoChecker, TemporaryError
from pipeline.schemas import Status, SubmissionIn
from pipeline.store import Store, Submission

logger = logging.getLogger(__name__)

# Longer than the slowest possible check, so that no submission is checked twice at once.
LEASE_SECONDS = 600


class Worker:
    def __init__(self, store: Store, checker: PhotoChecker | None, settings: Settings) -> None:
        self._store = store
        self._checker = checker
        self._settings = settings
        self._wake = threading.Event()
        self._stopping = False
        self._threads = [
            threading.Thread(target=self._run, name=f"check-{number}", daemon=True)
            for number in range(settings.worker_threads)
        ]

    def start(self) -> None:
        for thread in self._threads:
            thread.start()

    def stop(self) -> None:
        self._stopping = True
        self._wake.set()
        for thread in self._threads:
            thread.join(timeout=5)

    def wake(self) -> None:
        self._wake.set()

    def run_once(self) -> bool:
        """Check one submission. Return False when none is due."""
        submission = self._store.claim_next(LEASE_SECONDS)
        if submission is None:
            return False
        try:
            # Only a process that died mid-check can leave more attempts than allowed.
            if submission.attempts > self._settings.max_attempts:
                raise PermanentError("Too many attempts")
            self._check(submission)
        except Exception as error:
            self._handle_failure(submission, error)
        return True

    def _run(self) -> None:
        while not self._stopping:
            try:
                if self.run_once():
                    continue
            except Exception:
                logger.exception("The worker could not reach the database")
            self._wake.wait(self._settings.worker_poll_seconds)
            if not self._stopping:
                self._wake.clear()

    def _check(self, submission: Submission) -> None:
        data = SubmissionIn.model_validate_json(submission.payload)
        max_age = self._settings.max_food_age_hours
        if self._checker is None:
            status = Status.NEEDS_REVIEW
            concerns = details_concerns(data, max_age)
            reason = " ".join(["The photo was not checked automatically.", *concerns])
        else:
            status, reason = decide(self._checker.check(data), data, max_age)
            # The donor cannot undo a rejection, so a second look has to agree.
            if status is Status.REJECTED:
                second, _ = decide(self._checker.check(data), data, max_age)
                if second is not Status.REJECTED:
                    status = Status.NEEDS_REVIEW
                    reason = f"Two photo checks disagreed. One said: {reason}"
        self._store.finish(submission.id, status, reason)
        logger.info("Submission %s: %s", submission.id, status)

    def _handle_failure(self, submission: Submission, error: Exception) -> None:
        expected = isinstance(error, TemporaryError | PermanentError)
        logger.warning(
            "Check %s of submission %s failed: %s",
            submission.attempts,
            submission.id,
            error,
            exc_info=None if expected else error,
        )
        if isinstance(error, PermanentError) or submission.attempts >= self._settings.max_attempts:
            reason = "The automatic photo check could not be completed."
            self._store.finish(submission.id, Status.NEEDS_REVIEW, reason)
        else:
            delay = self._settings.retry_seconds * 2 ** (submission.attempts - 1)
            self._store.retry_later(submission.id, delay)
