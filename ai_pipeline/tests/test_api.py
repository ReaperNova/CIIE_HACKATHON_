import time
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from pipeline.config import Settings
from pipeline.main import create_app
from pipeline.photo_check import PermanentError, PhotoChecker, PhotoReport, TemporaryError
from pipeline.store import Store
from pipeline.worker import Worker
from tests.conftest import API_KEY, FakeChecker, payload, report, submission

AUTH = {"Authorization": f"Bearer {API_KEY}"}


def wait_for_result(client: TestClient, submission_id: str) -> dict:
    for _ in range(200):
        result = client.get(f"/submissions/{submission_id}", headers=AUTH).json()
        if result["status"] != "PENDING":
            return result
        time.sleep(0.02)
    raise AssertionError("Still pending")


def submit_and_wait(settings: Settings, checker: PhotoChecker | None, **changes: object) -> dict:
    with TestClient(create_app(settings, checker)) as client:
        response = client.post("/submissions", json=payload(**changes), headers=AUTH)
        assert response.status_code == 202
        return wait_for_result(client, response.json()["submission_id"])


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings, FakeChecker(report()))) as client:
        yield client


def test_the_backend_gets_an_approval(client: TestClient) -> None:
    response = client.post("/submissions", json=payload(), headers=AUTH)
    assert response.status_code == 202
    assert response.json()["status"] == "PENDING"
    assert wait_for_result(client, response.json()["submission_id"])["status"] == "APPROVED"


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}])
def test_the_api_key_is_required(client: TestClient, headers: dict) -> None:
    assert client.post("/submissions", json=payload(), headers=headers).status_code == 401
    assert client.get(f"/submissions/{uuid.uuid4()}", headers=headers).status_code == 401


def test_health_needs_no_key(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_unknown_and_invalid_submissions(client: TestClient) -> None:
    assert client.get(f"/submissions/{uuid.uuid4()}", headers=AUTH).status_code == 404
    response = client.post("/submissions", json=payload(food_name=""), headers=AUTH)
    assert response.status_code == 422


def test_a_repeated_request_is_checked_once(settings: Settings) -> None:
    checker, body = FakeChecker(report()), payload()
    with TestClient(create_app(settings, checker)) as client:
        ids = set()
        for _ in range(3):
            ids.add(client.post("/submissions", json=body, headers=AUTH).json()["submission_id"])
        assert len(ids) == 1
        wait_for_result(client, ids.pop())
    assert checker.calls == 1


def test_without_a_vision_key_nothing_is_approved(settings: Settings) -> None:
    result = submit_and_wait(settings, None)
    assert result["status"] == "NEEDS_REVIEW"
    assert "not checked automatically" in result["reason"]


def test_a_temporary_failure_is_retried(settings: Settings) -> None:
    checker = FakeChecker(TemporaryError("busy"), report())
    assert submit_and_wait(settings, checker)["status"] == "APPROVED"
    assert checker.calls == 2


@pytest.mark.parametrize(
    ("error", "calls"),
    [(TemporaryError("down"), 3), (PermanentError("bad photo"), 1), (RuntimeError("bug"), 3)],
)
def test_a_failed_check_goes_to_a_person(settings: Settings, error: Exception, calls: int) -> None:
    checker = FakeChecker(error)
    result = submit_and_wait(settings, checker)
    assert result["status"] == "NEEDS_REVIEW"
    assert checker.calls == calls


MOULDY = report(spoilage="definite", concern="Green mould on the bread.")


@pytest.mark.parametrize(("second", "status"), [(MOULDY, "REJECTED"), (report(), "NEEDS_REVIEW")])
def test_a_rejection_needs_two_checks_that_agree(
    settings: Settings, second: PhotoReport, status: str
) -> None:
    checker = FakeChecker(MOULDY, second)
    result = submit_and_wait(settings, checker)
    assert result["status"] == status
    assert "Green mould" in result["reason"]
    assert checker.calls == 2


def test_waiting_submissions_survive_a_restart(settings: Settings) -> None:
    store = Store(settings.database_url)
    waiting = store.add(submission())
    store.close()
    with TestClient(create_app(settings, FakeChecker(report()))) as client:
        assert wait_for_result(client, str(waiting.id))["status"] == "APPROVED"


def test_a_claimed_submission_is_not_given_to_a_second_worker(settings: Settings) -> None:
    store = Store(settings.database_url)
    added = store.add(submission())
    first = store.claim_next(lease_seconds=60)
    assert first is not None and first.id == added.id
    assert store.claim_next(lease_seconds=60) is None


def test_a_submission_that_keeps_killing_the_process_is_given_up(settings: Settings) -> None:
    store, checker = Store(settings.database_url), FakeChecker(report())
    added = store.add(submission())
    for _ in range(settings.max_attempts):
        store.claim_next(lease_seconds=0)
    Worker(store, checker, settings).run_once()
    assert store.get(added.id).status == "NEEDS_REVIEW"
    assert checker.calls == 0


def test_photo_checks_need_allowed_hosts() -> None:
    with pytest.raises(ValidationError, match="IMAGE_HOSTS"):
        Settings(_env_file=None, ai_pipeline_api_key=API_KEY, anthropic_api_key="k", image_hosts="")
