"""The real photo checkers, with the photo host and the model APIs replaced by local handlers."""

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
    PermanentError,
    TemporaryError,
    VisionChecker,
    prepare_photo,
)
from pipeline.providers import (
    CLAUDE_MODEL,
    GROK_MODEL,
    GROQ_MODEL,
    ClaudePhotoChecker,
    GrokPhotoChecker,
    GroqPhotoChecker,
    create_checker,
)
from tests.conftest import report, submission


def photo(size: tuple[int, int] = (3000, 1000), kind: str = "JPEG", **options: object) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", size, "orange").save(output, kind, **options)
    return output.getvalue()


def claude_answer(text: str, finished: bool = True) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "model": CLAUDE_MODEL,
            "content": [{"type": "text", "text": text}],
            "stop_reason": "end_turn" if finished else "max_tokens",
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        },
    )


def grok_answer(text: str, finished: bool = True) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "status": "completed" if finished else "incomplete",
            "output": [
                {"type": "reasoning", "summary": []},
                {"type": "message", "content": [{"type": "output_text", "text": text}]},
            ],
        },
    )


def groq_answer(text: str, finished: bool = True) -> httpx2.Response:
    choice = {"finish_reason": "stop" if finished else "length", "message": {"content": text}}
    return httpx2.Response(200, json={"choices": [choice]})


ANSWERS = {"claude": claude_answer, "grok": grok_answer, "groq": groq_answer}


@pytest.fixture(params=list(ANSWERS))
def provider(request: pytest.FixtureRequest) -> str:
    return request.param


Handler = Callable[[httpx2.Request], httpx2.Response]


def make_checker(
    provider: str, settings: Settings, model: Handler, host: Handler | None = None
) -> VisionChecker:
    images = httpx2.MockTransport(host or (lambda request: httpx2.Response(200, content=photo())))
    transport = httpx2.MockTransport(model)
    if provider == "grok":
        return GrokPhotoChecker(settings, transport, images)
    if provider == "groq":
        return GroqPhotoChecker(settings, transport, images)
    client = anthropic.Anthropic(
        api_key="test",
        max_retries=0,
        http_client=anthropic.DefaultHttpxClient(transport=transport),
    )
    return ClaudePhotoChecker(settings, client, images)


def test_the_model_gets_the_photo_and_the_details_but_not_the_location(
    provider: str, settings: Settings
) -> None:
    requests = []

    def model(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return ANSWERS[provider](report(visible_text="Dal").model_dump_json())

    checker = make_checker(provider, settings, model)
    assert checker.check(submission()) == report(visible_text="Dal")
    body = json.loads(requests[0].content)
    if provider == "claude":
        assert body["model"] == CLAUDE_MODEL
        assert body["output_config"]["format"]["type"] == "json_schema"
        image, details = body["messages"][0]["content"]
        encoded = image["source"]["data"]
    elif provider == "groq":
        assert str(requests[0].url) == "https://api.groq.com/openai/v1/chat/completions"
        assert body["model"] == GROQ_MODEL
        assert body["response_format"]["json_schema"]["strict"] is True
        image, details = body["messages"][1]["content"]
        encoded = image["image_url"]["url"].removeprefix("data:image/jpeg;base64,")
    else:
        assert str(requests[0].url) == "https://api.x.ai/v1/responses"
        assert body["model"] == GROK_MODEL
        assert body["text"]["format"]["schema"]["additionalProperties"] is False
        image, details = body["input"][1]["content"]
        encoded = image["image_url"].removeprefix("data:image/jpeg;base64,")
    assert max(Image.open(io.BytesIO(base64.b64decode(encoded))).size) == MAX_SIDE
    assert "Paneer Thali" in details["text"]
    assert "IIM Road" not in json.dumps(body)


@pytest.mark.parametrize(
    ("text", "finished"),
    [("", True), ('{"shows_food": "yes"}', True), (report().model_dump_json(), False)],
)
def test_an_unusable_answer_is_never_an_approval(
    provider: str, settings: Settings, text: str, finished: bool
) -> None:
    checker = make_checker(provider, settings, lambda request: ANSWERS[provider](text, finished))
    with pytest.raises((PermanentError, TemporaryError)):
        checker.check(submission())


@pytest.mark.parametrize(
    ("status", "expected"),
    [(429, TemporaryError), (529, TemporaryError), (400, PermanentError), (401, PermanentError)],
)
def test_model_errors(
    provider: str, settings: Settings, status: int, expected: type[Exception]
) -> None:
    error = {"type": "error", "error": {"type": "api_error", "message": "no"}}
    checker = make_checker(provider, settings, lambda request: httpx2.Response(status, json=error))
    with pytest.raises(expected):
        checker.check(submission())


def test_the_key_picks_the_provider(settings: Settings) -> None:
    def chosen(**keys: str) -> VisionChecker | None:
        values = {"ai_pipeline_api_key": "k" * 16, "image_hosts": "photos.example.com", **keys}
        return create_checker(Settings(_env_file=None, **values))

    assert chosen() is None
    assert isinstance(chosen(groq_api_key="gsk_1"), GroqPhotoChecker)
    assert isinstance(chosen(xai_api_key="xai-1"), GrokPhotoChecker)
    assert isinstance(chosen(anthropic_api_key="sk-1"), ClaudePhotoChecker)
    with pytest.raises(ValueError, match="only one"):
        chosen(xai_api_key="xai-1", anthropic_api_key="sk-1")
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        chosen(xai_api_key="gsk_1")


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
        make_checker("grok", settings, unexpected, unexpected).check(submission(image_url=url))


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
    checker = make_checker(
        "grok", settings, lambda request: grok_answer("{}"), lambda request: response
    )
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
