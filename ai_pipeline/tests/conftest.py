import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from pipeline.config import Settings
from pipeline.photo_check import PhotoReport
from pipeline.schemas import SubmissionIn

API_KEY = "test-key-that-is-long-enough"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        ai_pipeline_api_key=API_KEY,
        database_url=f"sqlite:///{tmp_path}/test.db",
        groq_api_key="",
        xai_api_key="",
        anthropic_api_key="",
        vision_model="",
        image_hosts="photos.example.com",
        worker_poll_seconds=0.05,
        retry_seconds=0,
        max_attempts=3,
    )


def payload(**changes: object) -> dict:
    """The body that the backend's HttpAIClient sends."""
    now = datetime.now(UTC)
    return {
        "listing_id": str(uuid.uuid4()),
        "food_name": "Paneer Thali",
        "description": "Rice, dal and paneer, cooked this morning",
        "image_url": "https://photos.example.com/a.jpg",
        "prepared_at": (now - timedelta(hours=2)).isoformat(),
        "pickup_deadline": (now + timedelta(hours=3)).isoformat(),
        "total_quantity": 20,
        "location": {"latitude": 23.03, "longitude": 72.53, "address": "IIM Road"},
        **changes,
    }


def submission(**changes: object) -> SubmissionIn:
    return SubmissionIn.model_validate(payload(**changes))


def report(**changes: object) -> PhotoReport:
    values = {
        "observations": "A steel plate with rice and paneer.",
        "shows_food": "yes",
        "matches_name": "yes",
        "spoilage": "none",
        "unsafe_text": "none",
        "addresses_reviewer": False,
        "visible_text": "",
        "concern": "",
        **changes,
    }
    return PhotoReport.model_validate(values)


class FakeChecker:
    """Gives the prepared answers in order, and repeats the last one."""

    def __init__(self, *answers: PhotoReport | Exception) -> None:
        self.answers, self.calls = list(answers), 0

    def check(self, data: SubmissionIn) -> PhotoReport:
        answer = self.answers[min(self.calls, len(self.answers) - 1)]
        self.calls += 1
        if isinstance(answer, Exception):
            raise answer
        return answer
