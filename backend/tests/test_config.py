import pytest
from pydantic import ValidationError

from app.core.config import Settings

REQUIRED = {"database_url": "postgresql://localhost/x", "jwt_secret": "s" * 32}


def load(**values) -> Settings:
    return Settings(_env_file=None, **(REQUIRED | values))


def test_product_defaults_match_spec() -> None:
    settings = load()
    assert settings.student_radius_km == 3
    assert settings.ngo_radius_km == 10
    assert settings.student_max_per_listing == 2
    assert settings.release_lead_minutes == 60
    assert settings.notification_poll_seconds == 30
    assert settings.max_image_mb == 5


@pytest.mark.parametrize("scheme", ["postgres", "postgresql"])
def test_hosted_database_urls_use_psycopg(scheme: str) -> None:
    settings = load(database_url=f"{scheme}://host/db")
    assert settings.database_url == "postgresql+psycopg://host/db"


def test_short_jwt_secret_is_rejected() -> None:
    with pytest.raises(ValidationError):
        load(jwt_secret="short")


def test_cors_origins_are_split_on_commas() -> None:
    settings = load(cors_origins="https://a.example, https://b.example/")
    assert settings.cors_origin_list == ["https://a.example", "https://b.example"]
