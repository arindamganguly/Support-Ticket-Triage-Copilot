from functools import lru_cache
from pathlib import Path
from typing import Literal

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

PLACEHOLDER_AUTH_SECRETS = {
    "",
    "replace-with-a-long-random-secret",
    "replace-with-a-long-random-server-secret",
    "changeme",
    "secret",
}

PLACEHOLDER_SMTP_HOSTS = {
    "",
    "smtp.example.com",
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
    frontend_url: str = Field(default="http://localhost:3000", alias="FRONTEND_URL")
    llm_timeout_seconds: float = Field(default=20.0, alias="LLM_TIMEOUT_SECONDS")
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/support_triage",
        alias="DATABASE_URL",
    )
    auth_secret: str = Field(default="", alias="AUTH_SECRET")
    access_token_expire_minutes: int = Field(default=1440, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    cookie_secure: bool = Field(default=False, alias="COOKIE_SECURE")
    cookie_samesite: Literal["lax", "strict", "none"] = Field(
        default="lax", alias="COOKIE_SAMESITE"
    )
    cookie_domain: str | None = Field(default=None, alias="COOKIE_DOMAIN")
    auth_cookie_name: str = Field(default="sttc_session", alias="AUTH_COOKIE_NAME")
    csrf_cookie_name: str = Field(default="sttc_csrf", alias="CSRF_COOKIE_NAME")
    login_rate_limit_attempts: int = Field(default=5, alias="LOGIN_RATE_LIMIT_ATTEMPTS")
    login_rate_limit_window_seconds: int = Field(
        default=60, alias="LOGIN_RATE_LIMIT_WINDOW_SECONDS"
    )

    # SMTP email delivery
    smtp_host: str = Field(default="", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_username: str = Field(default="", alias="SMTP_USERNAME")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD")
    smtp_from_email: str = Field(default="no-reply@example.com", alias="SMTP_FROM_EMAIL")
    smtp_from_name: str = Field(
        default="Support Ticket Triage Copilot", alias="SMTP_FROM_NAME"
    )
    smtp_use_tls: bool = Field(default=True, alias="SMTP_USE_TLS")

    # OTP verification settings
    otp_hash_secret: str = Field(default="", alias="OTP_HASH_SECRET")
    otp_expiry_minutes: int = Field(default=10, alias="OTP_EXPIRY_MINUTES")
    otp_resend_cooldown_seconds: int = Field(default=60, alias="OTP_RESEND_COOLDOWN_SECONDS")
    otp_max_attempts: int = Field(default=5, alias="OTP_MAX_ATTEMPTS")
    otp_max_sends_per_hour: int = Field(default=5, alias="OTP_MAX_SENDS_PER_HOUR")
    otp_resend_ip_limit_per_hour: int = Field(
        default=20, alias="OTP_RESEND_IP_LIMIT_PER_HOUR"
    )

    # SLA checker settings
    sla_checker_enabled: bool = Field(default=True, alias="SLA_CHECKER_ENABLED")
    sla_check_interval_seconds: int = Field(
        default=60, ge=5, le=86400, alias="SLA_CHECK_INTERVAL_SECONDS"
    )

    # Knowledge Base & RAG settings
    embedding_provider: str = Field(default="gemini", alias="EMBEDDING_PROVIDER")
    embedding_model: str = Field(default="gemini-embedding-001", alias="EMBEDDING_MODEL")
    embedding_api_key: str = Field(default="", alias="EMBEDDING_API_KEY")
    knowledge_storage_dir: str = Field(
        default="storage/knowledge_docs", alias="KNOWLEDGE_STORAGE_DIR"
    )
    knowledge_upload_max_mb: int = Field(
        default=10, ge=1, le=50, alias="KNOWLEDGE_UPLOAD_MAX_MB"
    )
    knowledge_chunk_size: int = Field(
        default=700, ge=100, le=2000, alias="KNOWLEDGE_CHUNK_SIZE"
    )
    knowledge_chunk_overlap: int = Field(
        default=100, ge=0, le=500, alias="KNOWLEDGE_CHUNK_OVERLAP"
    )
    knowledge_retrieval_top_k: int = Field(
        default=5, ge=1, le=20, alias="KNOWLEDGE_RETRIEVAL_TOP_K"
    )
    knowledge_similarity_threshold: float | None = Field(
        default=None, ge=0.0, le=1.0, alias="KNOWLEDGE_SIMILARITY_THRESHOLD"
    )

    # Customer Feedback & AI Quality settings (Day 11)
    feedback_token_expiry_days: int = Field(
        default=30, ge=1, le=365, alias="FEEDBACK_TOKEN_EXPIRY_DAYS"
    )
    feedback_comment_max_length: int = Field(
        default=1000, ge=100, le=5000, alias="FEEDBACK_COMMENT_MAX_LENGTH"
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
    def resolved_embedding_api_key(self) -> str:
        """Return configured embedding API key or reuse GEMINI_API_KEY when provider is gemini."""
        explicit = self.embedding_api_key.strip()
        if explicit and explicit.lower() not in PLACEHOLDER_API_KEYS:
            return explicit
        if self.embedding_provider.strip().lower() == "gemini" and self.has_valid_api_key:
            return self.gemini_api_key.strip()
        return ""

    @property
    def has_valid_embedding_key(self) -> bool:
        """Return True when a non-placeholder embedding API key is available."""
        return bool(self.resolved_embedding_api_key)

    @property
    def knowledge_storage_path(self) -> Path:
        """Return resolved directory for uploaded Knowledge Base files (outside frontend)."""
        raw = Path(self.knowledge_storage_dir.strip() or "storage/knowledge_docs")
        if raw.is_absolute():
            return raw
        return BACKEND_DIR / raw

    @property
    def has_smtp_config(self) -> bool:
        """Return True when a non-placeholder SMTP host is configured."""
        return self.smtp_host.strip().lower() not in PLACEHOLDER_SMTP_HOSTS

    @property
    def cors_origins(self) -> list[str]:
        """Parse allowed CORS origins from FRONTEND_ORIGIN (never wildcard)."""
        origins = [
            item.strip().rstrip("/")
            for item in self.frontend_origin.split(",")
            if item.strip() and item.strip() != "*"
        ]
        return origins or ["http://localhost:3000"]

    def get_auth_secret(self) -> str:
        """Return a validated signing secret or raise RuntimeError if missing/placeholder."""
        secret = self.auth_secret.strip()
        if secret.lower() in PLACEHOLDER_AUTH_SECRETS or len(secret) < 16:
            raise RuntimeError(
                "AUTH_SECRET must be configured with a strong secret (at least 16 characters)."
            )
        return secret

    def get_otp_hash_secret(self) -> str:
        """Return a validated OTP HMAC secret separate from the JWT signing secret."""
        secret = self.otp_hash_secret.strip()
        if secret.lower() in PLACEHOLDER_AUTH_SECRETS or len(secret) < 16:
            raise RuntimeError(
                "OTP_HASH_SECRET must be configured with a strong secret (at least 16 characters)."
            )
        return secret


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
