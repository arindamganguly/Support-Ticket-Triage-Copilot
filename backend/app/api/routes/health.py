from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.config import Settings, get_settings

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Health check response without exposing secrets."""

    status: str
    app_name: str
    version: str
    llm_provider: str
    llm_model: str
    provider_configured: bool
    fallback_mode: bool


@router.get("/health", response_model=HealthResponse)
async def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return backend health and LLM provider configuration status."""
    configured = settings.has_valid_api_key
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=settings.app_version,
        llm_provider=settings.llm_provider,
        llm_model=settings.llm_model,
        provider_configured=configured,
        fallback_mode=not configured,
    )
