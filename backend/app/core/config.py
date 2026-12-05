from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"

PLACEHOLDER_API_KEYS = {
    "",
    "your_api_key_here",
    "your_supported_model_name",
    "changeme",
}


def normalize_database_url(url: str) -> str:
    """Normalize PostgreSQL URLs to use the psycopg v3 SQLAlchemy dialect."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "Support Ticket Triage Copilot API"
    app_version: str = "0.1.0"
    llm_provider: str = Field(default="gemini", alias="LLM_PROVIDER")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    llm_model: str = Field(default="gemini-2.5-flash", alias="LLM_MODEL")
    frontend_origin: str = Field(default="http://localhost:3000", alias="FRONTEND_ORIGIN")
    llm_timeout_seconds: float = Field(default=20.0, alias="LLM_TIMEOUT_SECONDS")
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/support_triage",
        alias="DATABASE_URL",
    )

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE) if ENV_FILE.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @property
    def sqlalchemy_database_url(self) -> str:
        """Return the SQLAlchemy-compatible database URL."""
        return normalize_database_url(self.database_url)

    @property
    def has_valid_api_key(self) -> bool:
        """Return True when a non-placeholder API key is configured for the active provider."""
        provider = self.llm_provider.strip().lower()
        if provider == "gemini":
            key = self.gemini_api_key.strip()
            return bool(key) and key.lower() not in PLACEHOLDER_API_KEYS
        return False

    @property
    def cors_origins(self) -> list[str]:
        """Parse allowed CORS origins from FRONTEND_ORIGIN."""
        origins = [item.strip() for item in self.frontend_origin.split(",") if item.strip()]
        return origins or ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
