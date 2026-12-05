from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.triage import TriageRequest, TriageResponse
from app.services.triage_service import TriageService

router = APIRouter(prefix="/triage", tags=["triage"])


def get_triage_service(settings: Settings = Depends(get_settings)) -> TriageService:
    """Dependency providing a TriageService instance."""
    return TriageService(settings=settings)


@router.post("", response_model=TriageResponse)
async def triage_ticket(
    payload: TriageRequest,
    service: TriageService = Depends(get_triage_service),
) -> TriageResponse:
    """Classify a single customer support ticket and draft an initial reply."""
    return await service.triage_ticket(payload.ticket_text)
