import httpx
import pytest

from app.core.config import Settings
from app.core.errors import ServiceUnavailableError
from app.services.storage import SupabaseStorage

SETTINGS = Settings(
    _env_file=None,
    database_url="postgresql://localhost/x",
    jwt_secret="s" * 32,
    supabase_url="https://project.supabase.co/",
    supabase_service_key="service-key",
    supabase_image_bucket="listing-images",
)


def test_upload_and_delete_address_the_same_file() -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={})

    storage = SupabaseStorage(SETTINGS, httpx.MockTransport(handle))
    url = storage.upload(b"photo", "image/webp")
    storage.delete(url)

    upload, delete = requests
    assert url.startswith(
        "https://project.supabase.co/storage/v1/object/public/listing-images/"
    ) and url.endswith(".webp")
    assert upload.method == "POST"
    assert upload.headers["content-type"] == "image/webp"
    assert upload.headers["apikey"] == "service-key"
    assert delete.method == "DELETE"
    assert upload.url == delete.url == url.replace("/public/", "/")


def test_failed_upload_hides_the_details() -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(400, text="secret detail"))
    with pytest.raises(ServiceUnavailableError) as caught:
        SupabaseStorage(SETTINGS, transport).upload(b"photo", "image/png")
    assert "secret detail" not in caught.value.message


def test_delete_never_raises() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    SupabaseStorage(SETTINGS, httpx.MockTransport(refuse)).delete("https://x.test/a.png")
