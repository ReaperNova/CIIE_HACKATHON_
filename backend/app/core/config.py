from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.models.enums import AIApprovalStatus


class Settings(BaseSettings):
    """All runtime configuration. Every field maps to an environment variable."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str

    jwt_secret: SecretStr = Field(min_length=32)
    access_token_minutes: int = Field(default=15, gt=0)
    refresh_token_days: int = Field(default=7, gt=0)
    admin_email: str = ""
    admin_password: SecretStr = SecretStr("")

    supabase_url: str = ""
    supabase_service_key: SecretStr = SecretStr("")
    supabase_image_bucket: str = ""
    max_image_mb: int = Field(default=5, gt=0)

    ai_mock_mode: bool = True
    ai_pipeline_url: str = ""
    ai_pipeline_api_key: SecretStr = SecretStr("")
    # What the mock client answers for every listing.
    ai_mock_result: AIApprovalStatus = AIApprovalStatus.APPROVED
    ai_timeout_seconds: float = Field(default=10, gt=0)
    ai_max_attempts: int = Field(default=3, gt=0)
    ai_retry_backoff_seconds: float = Field(default=1, ge=0)
    # Check the donor's text locally when the pipeline cannot give an answer.
    ai_fallback_enabled: bool = True
    ai_poll_seconds: int = Field(default=10, gt=0)

    student_radius_km: float = Field(default=3, gt=0)
    ngo_radius_km: float = Field(default=10, gt=0)
    student_max_per_listing: int = Field(default=2, gt=0)
    release_lead_minutes: int = Field(default=60, ge=0)
    pickup_reminder_minutes: int = Field(default=30, ge=0)
    sweep_seconds: int = Field(default=60, gt=0)
    notification_poll_seconds: int = Field(default=30, gt=0)

    cors_origins: str = "http://localhost:5173"

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        """Accept the plain URLs that Supabase and Render hand out."""
        for prefix in ("postgresql://", "postgres://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value.removeprefix(prefix)
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        # Browsers send the origin without a trailing slash.
        origins = (origin.strip().rstrip("/") for origin in self.cors_origins.split(","))
        return [origin for origin in origins if origin]


@lru_cache
def get_settings() -> Settings:
    return Settings()
