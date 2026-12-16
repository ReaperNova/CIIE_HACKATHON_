"""The companies whose vision models can check a photo. The key in the settings picks one."""

import base64
from abc import abstractmethod

import anthropic
import httpx2
from pydantic import SecretStr, ValidationError

from pipeline.config import Settings
from pipeline.photo_check import (
    INSTRUCTIONS,
    PermanentError,
    PhotoReport,
    TemporaryError,
    VisionChecker,
)

CLAUDE_MODEL = "claude-opus-5-5"
GROK_MODEL = "grok-4.7"
GROQ_MODEL = "qwen/qwen3.8-27b"
XAI_BASE_URL = "https://api.x.ai/v1"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
MODEL_TIMEOUT_SECONDS = 60


def create_checker(settings: Settings) -> VisionChecker | None:
    if settings.groq_api_key.get_secret_value():
        return GroqPhotoChecker(settings)
    if settings.xai_api_key.get_secret_value():
        return GrokPhotoChecker(settings)
    if settings.anthropic_api_key.get_secret_value():
        return ClaudePhotoChecker(settings)
    return None


class ClaudePhotoChecker(VisionChecker):
    def __init__(
        self,
        settings: Settings,
        client: anthropic.Anthropic | None = None,
        image_transport: httpx2.BaseTransport | None = None,
    ) -> None:
        super().__init__(settings, image_transport)
        self._model = settings.vision_model or CLAUDE_MODEL
        self._client = client or anthropic.Anthropic(
            api_key=settings.anthropic_api_key.get_secret_value(),
            timeout=MODEL_TIMEOUT_SECONDS,
            max_retries=1,
        )

    def _ask(self, photo: bytes, details: str) -> PhotoReport:
        image = {"type": "base64", "media_type": "image/jpeg", "data": _base64(photo)}
        try:
            response = self._client.messages.parse(
                model=self._model,
                max_tokens=16000,
                system=INSTRUCTIONS,
                output_config={"effort": "medium"},
                output_format=PhotoReport,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "image", "source": image},
                            {"type": "text", "text": details},
                        ],
                    }
                ],
            )
        except (anthropic.RateLimitError, anthropic.APIConnectionError) as error:
            raise TemporaryError(repr(error)) from error
        except anthropic.APIStatusError as error:
            kind = TemporaryError if error.status_code >= 500 else PermanentError
            raise kind(f"HTTP {error.status_code}: {error.message}") from error
        except ValidationError as error:
            raise TemporaryError("The model's answer did not match the schema") from error
        # A refusal or a cut-off answer is not an opinion about the food.
        if response.stop_reason != "end_turn" or response.parsed_output is None:
            raise PermanentError(f"No usable answer (stop reason {response.stop_reason})")
        return response.parsed_output


class _HttpChecker(VisionChecker):
    """A provider that is called with plain HTTP."""

    base_url: str
    path: str

    def __init__(
        self,
        settings: Settings,
        model: str,
        key: SecretStr,
        transport: httpx2.BaseTransport | None,
        image_transport: httpx2.BaseTransport | None,
    ) -> None:
        super().__init__(settings, image_transport)
        self._model = settings.vision_model or model
        self._client = httpx2.Client(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {key.get_secret_value()}"},
            timeout=MODEL_TIMEOUT_SECONDS,
            transport=transport,
        )

    @abstractmethod
    def _body(self, image_url: str, details: str) -> dict: ...

    @abstractmethod
    def _text(self, answer: dict) -> str:
        """Return the model's text. Raise PermanentError if it refused or was cut off, because
        that is not an opinion about the food."""

    def _ask(self, photo: bytes, details: str) -> PhotoReport:
        body = self._body(f"data:image/jpeg;base64,{_base64(photo)}", details)
        try:
            response = self._client.post(self.path, json=body)
        except httpx2.HTTPError as error:
            raise TemporaryError(repr(error)) from error
        if not response.is_success:
            temporary = response.status_code >= 500 or response.status_code == 429
            kind = TemporaryError if temporary else PermanentError
            raise kind(f"HTTP {response.status_code}: {response.text[:300]}")
        try:
            return PhotoReport.model_validate_json(self._text(response.json()))
        except (ValueError, KeyError, TypeError, IndexError) as error:
            raise TemporaryError("The model's answer did not match the schema") from error


class GrokPhotoChecker(_HttpChecker):
    """Grok, through xAI's Responses API."""

    base_url = XAI_BASE_URL
    path = "/responses"

    def __init__(
        self,
        settings: Settings,
        transport: httpx2.BaseTransport | None = None,
        image_transport: httpx2.BaseTransport | None = None,
    ) -> None:
        super().__init__(settings, GROK_MODEL, settings.xai_api_key, transport, image_transport)

    def _body(self, image_url: str, details: str) -> dict:
        return {
            "model": self._model,
            "store": False,
            "reasoning": {"effort": "medium"},
            "input": [
                {"role": "system", "content": INSTRUCTIONS},
                {
                    "role": "user",
                    "content": [
                        {"type": "input_image", "image_url": image_url},
                        {"type": "input_text", "text": details},
                    ],
                },
            ],
            "text": {"format": {"type": "json_schema", **_schema()}},
        }

    def _text(self, answer: dict) -> str:
        if answer["status"] != "completed":
            raise PermanentError(f"No usable answer (status {answer['status']})")
        return "".join(
            part["text"]
            for item in answer["output"]
            if item["type"] == "message"
            for part in item["content"]
            if part["type"] == "output_text"
        )


class GroqPhotoChecker(_HttpChecker):
    """An open model hosted by Groq, through its Chat Completions API."""

    base_url = GROQ_BASE_URL
    path = "/chat/completions"

    def __init__(
        self,
        settings: Settings,
        transport: httpx2.BaseTransport | None = None,
        image_transport: httpx2.BaseTransport | None = None,
    ) -> None:
        super().__init__(settings, GROQ_MODEL, settings.groq_api_key, transport, image_transport)

    def _body(self, image_url: str, details: str) -> dict:
        return {
            "model": self._model,
            "messages": [
                {"role": "system", "content": INSTRUCTIONS},
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": image_url}},
                        {"type": "text", "text": details},
                    ],
                },
            ],
            # The default makes this model invent text in some answers.
            "temperature": 0.2,
            "response_format": {"type": "json_schema", "json_schema": _schema()},
        }

    def _text(self, answer: dict) -> str:
        choice = answer["choices"][0]
        if choice["finish_reason"] != "stop":
            raise PermanentError(f"No usable answer (finish reason {choice['finish_reason']})")
        return choice["message"]["content"]


def _schema() -> dict:
    return {"name": "photo_report", "strict": True, "schema": PhotoReport.model_json_schema()}


def _base64(photo: bytes) -> str:
    return base64.standard_b64encode(photo).decode()
