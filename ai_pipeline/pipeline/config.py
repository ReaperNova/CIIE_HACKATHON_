from functools import lru_cache

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration. Every field maps to an environment variable."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Shared with the SecondServe backend, which sends it as a bearer token.
    ai_pipeline_api_key: SecretStr = Field(min_length=16)
    database_url: str = "sqlite:///./submissions.db"

    # Without a key no photo is checked, so every submission goes to a person.
    anthropic_api_key: SecretStr = SecretStr("")
    vision_model: str = "claude-opus-5-5"
    # Photos are downloaded only from these hosts, such as abc.supabase.co.
    image_hosts: str = ""
    max_image_mb: int = Field(default=10, gt=0)

    # A longer gap between preparation and pickup goes to a person.
    max_food_age_hours: float = Field(default=24, gt=0)

    max_attempts: int = Field(default=3, gt=0)
    retry_seconds: float = Field(default=15, ge=0)
    worker_poll_seconds: float = Field(default=5, gt=0)
    worker_threads: int = Field(default=2, gt=0)

    @model_validator(mode="after")
    def photo_check_needs_hosts(self) -> "Settings":
        if self.anthropic_api_key.get_secret_value() and not self.image_host_set:
            raise ValueError("IMAGE_HOSTS is required when ANTHROPIC_API_KEY is set")
        return self

    @property
    def image_host_set(self) -> frozenset[str]:
        hosts = (host.strip().lower() for host in self.image_hosts.split(","))
        return frozenset(host for host in hosts if host)


@lru_cache
def get_settings() -> Settings:
    return Settings()
