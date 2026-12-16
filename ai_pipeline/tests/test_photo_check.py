"""The real photo checker, with the photo host and the Claude API replaced by local handlers."""

import base64
import io
import json
from collections.abc import Callable

import anthropic
import httpx2
import pytest
from PIL import Image

from pipeline.config import Settings
from pipeline.photo_check import (
    MAX_SIDE,
    ClaudePhotoChecker,
    PermanentError,
    TemporaryError,
    prepare_photo,
)
from tests.conftest import report, submission


def photo(size: tuple[int, int] = (3000, 1000), kind: str = "JPEG", **options: object) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", size, "orange").save(output, kind, **options)
    return output.getvalue()


def answer(text: str, stop_reason: str = "end_turn") -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": "claude-opus-5-5",
            "content": [{"type": "text", "text": text}],
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        },
    )


Handler = Callable[[httpx2.Request], httpx2.Response]


def make_checker(settings: Settings, model: Handler, host: Handler | None = None):
    return ClaudePhotoChecker(
        settings,
        client=anthropic.Anthropic(
            api_key="test",
            max_retries=0,
            http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(model)),
        ),
        image_transport=httpx2.MockTransport(
            host or (lambda request: httpx2.Response(200, content=photo()))
        ),
    )


def test_the_model_gets_the_photo_and_the_details_but_not_the_location(settings: Settings) -> None:
    requests = []

    def model(request: httpx2.Request) -> httpx2.Response:
        requests.append(json.loads(request.content))
        return answer(report(visible_text="Dal").model_dump_json())

    assert make_checker(settings, model).check(submission()) == report(visible_text="Dal")
    body = requests[0]
    assert body["model"] == settings.vision_model
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert body["output_config"]["effort"] == "medium"
    image, details = body["messages"][0]["content"]
    sent = Image.open(io.BytesIO(base64.b64decode(image["source"]["data"])))
    assert max(sent.size) == MAX_SIDE
    assert "Paneer Thali" in details["text"]
    assert "IIM Road" not in json.dumps(body)


@pytest.mark.parametrize(
    "response", [answer("", "refusal"), answer('{"shows_food": "yes"', "max_tokens")]
)
def test_an_unusable_answer_is_never_an_approval(
    settings: Settings, response: httpx2.Response
) -> None:
    with pytest.raises((PermanentError, TemporaryError)):
        make_checker(settings, lambda request: response).check(submission())


@pytest.mark.parametrize(
    ("status", "expected"),
    [(429, TemporaryError), (529, TemporaryError), (400, PermanentError), (401, PermanentError)],
)
def test_model_errors(settings: Settings, status: int, expected: type[Exception]) -> None:
    error = {"type": "error", "error": {"type": "api_error", "message": "no"}}
    checker = make_checker(settings, lambda request: httpx2.Response(status, json=error))
    with pytest.raises(expected):
        checker.check(submission())


@pytest.mark.parametrize(
    "url",
    [
        "http://photos.example.com/a.jpg",
        "https://169.254.169.254/latest/meta-data",
        "https://photos.example.com.evil.test/a.jpg",
        "https://photos.example.com@evil.test/a.jpg",
        "https://photos.example.com:8443/a.jpg",
        "https://photos.example.com:bad/a.jpg",
        "file:///etc/passwd",
    ],
)
def test_photos_come_only_from_allowed_hosts(settings: Settings, url: str) -> None:
    def unexpected(request: httpx2.Request) -> httpx2.Response:
        raise AssertionError("Nothing should be requested")

    with pytest.raises(PermanentError):
        make_checker(settings, unexpected, unexpected).check(submission(image_url=url))


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        (httpx2.Response(404), PermanentError),
        (httpx2.Response(302, headers={"Location": "https://evil.test"}), PermanentError),
        (httpx2.Response(503), TemporaryError),
        (httpx2.Response(200, content=b"not a photo"), PermanentError),
        (httpx2.Response(200, content=b"x" * (11 * 1024 * 1024)), PermanentError),
    ],
)
def test_photo_download_problems(
    settings: Settings, response: httpx2.Response, expected: type[Exception]
) -> None:
    checker = make_checker(settings, lambda request: answer("{}"), lambda request: response)
    with pytest.raises(expected):
        checker.check(submission())


@pytest.mark.parametrize("kind", ["JPEG", "PNG", "WEBP"])
def test_photos_are_turned_upright_and_lose_their_metadata(kind: str) -> None:
    exif = Image.Exif()
    exif[0x0112] = 6  # rotated by 90 degrees
    exif[0x010F] = "PhoneMaker"
    result = Image.open(io.BytesIO(prepare_photo(photo((400, 200), kind, exif=exif))))
    assert result.size == (200, 400)
    assert not result.getexif()
