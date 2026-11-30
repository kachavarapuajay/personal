from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="OPENTALLY_", env_file=".env", extra="ignore")

    app_name: str = "OpenTally"
    database_url: str = "sqlite:///./opentally.db"

    # Security
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 12
    refresh_token_days: int = 30
    # Shared secret the connector uses once, to register a company and get its token
    setup_key: str = "change-me-setup-key"

    # Bootstrap admin (created on first start if no users exist)
    admin_email: str = "admin@example.com"
    admin_password: str = "admin12345"

    # App behaviour
    default_company_days: int = 365
    cors_origins: str = "*"
    timezone: str = "Asia/Kolkata"

    # Reminder delivery (optional). Without SMTP, the API returns share links.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
