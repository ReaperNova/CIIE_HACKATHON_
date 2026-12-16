"""The companies whose vision models can check a photo. The key in the settings picks one."""

import base64

import anthropic
import httpx2
from pydantic import ValidationError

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
XAI_BASE_URL = "https://api.x.ai/v1"
MODEL_TIMEOUT_SECONDS = 60


def create_checker(settings: Settings) -> VisionChecker | None:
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


class GrokPhotoChecker(VisionChecker):
    """xAI's Responses API."""

    def __init__(
        self,
        settings: Settings,
        transport: httpx2.BaseTransport | None = None,
        image_transport: httpx2.BaseTransport | None = None,
    ) -> None:
        super().__init__(settings, image_transport)
        self._model = settings.vision_model or GROK_MODEL
        self._client = httpx2.Client(
            base_url=XAI_BASE_URL,
            headers={"Authorization": f"Bearer {settings.xai_api_key.get_secret_value()}"},
            timeout=MODEL_TIMEOUT_SECONDS,
            transport=transport,
        )

    def _ask(self, photo: bytes, details: str) -> PhotoReport:
        body = {
            "model": self._model,
            "store": False,
            "reasoning": {"effort": "medium"},
            "input": [
                {"role": "system", "content": INSTRUCTIONS},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_image",
                            "image_url": f"data:image/jpeg;base64,{_base64(photo)}",
                        },
                        {"type": "input_text", "text": details},
                    ],
                },
            ],
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "photo_report",
                    "schema": PhotoReport.model_json_schema(),
                    "strict": True,
                }
            },
        }
        try:
            response = self._client.post("/responses", json=body)
        except httpx2.HTTPError as error:
            raise TemporaryError(repr(error)) from error
        if not response.is_success:
            temporary = response.status_code >= 500 or response.status_code == 429
            kind = TemporaryError if temporary else PermanentError
            raise kind(f"HTTP {response.status_code}: {response.text[:300]}")
        try:
            answer = response.json()
            # A refusal or a cut-off answer is not an opinion about the food.
            if answer["status"] != "completed":
                raise PermanentError(f"No usable answer (status {answer['status']})")
            text = "".join(
                part["text"]
                for item in answer["output"]
                if item["type"] == "message"
                for part in item["content"]
                if part["type"] == "output_text"
            )
            return PhotoReport.model_validate_json(text)
        except (ValueError, KeyError, TypeError) as error:
            raise TemporaryError("The model's answer did not match the schema") from error


def _base64(photo: bytes) -> str:
    return base64.standard_b64encode(photo).decode()
