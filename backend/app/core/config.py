from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_ENV_PATH = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables / root .env."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_ENV_PATH), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: str = "development"
    frontend_origin: str = "http://localhost:5173"

    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""

    gemini_api_key: str = ""
    admin_email_allowlist: str = ""

    @property
    def admin_emails(self) -> set[str]:
        return {
            email.strip().lower()
            for email in self.admin_email_allowlist.split(",")
            if email.strip()
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()

