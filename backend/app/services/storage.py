"""Listing photos. They go to Supabase Storage, and Postgres keeps only the public URL."""

import io
import logging
import uuid
from typing import Protocol

import httpx
from PIL import Image

from app.core.config import Settings, get_settings
from app.core.errors import InvalidInputError, ServiceUnavailableError

logger = logging.getLogger(__name__)

CONTENT_TYPES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


class ImageStorage(Protocol):
    def upload(self, content: bytes, content_type: str) -> str:
        """Store the photo and return its public URL."""

    def delete(self, url: str) -> None:
        """Remove a photo. Never raises: a leftover file is harmless."""


def validate_image(content: bytes) -> str:
    """Return the content type, read from the file itself and not from what the client claims."""
    max_mb = get_settings().max_image_mb
    if len(content) > max_mb * 1024 * 1024:
        raise InvalidInputError(photo=f"The photo must be {max_mb} MB or smaller.")
    try:
        with Image.open(io.BytesIO(content), formats=list(CONTENT_TYPES)) as image:
            image.verify()
            return CONTENT_TYPES[image.format or ""]
    except Exception as error:  # Pillow raises many types for damaged files
        raise InvalidInputError(photo="Upload a JPG, PNG or WebP photo.") from error


class SupabaseStorage:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None) -> None:
        key = settings.supabase_service_key.get_secret_value()
        self._bucket = settings.supabase_image_bucket
        self._base_url = f"{settings.supabase_url.rstrip('/')}/storage/v1/object"
        self._client = httpx.Client(
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=30,
            transport=transport,
        )

    @property
    def _public_prefix(self) -> str:
        return f"{self._base_url}/public/{self._bucket}/"

    def upload(self, content: bytes, content_type: str) -> str:
        name = f"{uuid.uuid4()}.{EXTENSIONS[content_type]}"
        try:
            self._client.post(
                f"{self._base_url}/{self._bucket}/{name}",
                content=content,
                headers={"Content-Type": content_type},
            ).raise_for_status()
        except httpx.HTTPError as error:
            logger.exception("Photo upload failed")
            raise ServiceUnavailableError(
                "We could not save the photo. Please try again.", "photo_upload_failed"
            ) from error
        return self._public_prefix + name

    def delete(self, url: str) -> None:
        name = url.removeprefix(self._public_prefix)
        try:
            self._client.delete(f"{self._base_url}/{self._bucket}/{name}").raise_for_status()
        except httpx.HTTPError:
            logger.exception("Could not delete photo %s", name)


def get_storage() -> ImageStorage:
    settings = get_settings()
    if not (
        settings.supabase_url
        and settings.supabase_service_key.get_secret_value()
        and settings.supabase_image_bucket
    ):
        raise ServiceUnavailableError(
            "Photo uploads are not set up yet.", "photo_storage_not_configured"
        )
    return SupabaseStorage(settings)
