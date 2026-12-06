from fastapi import APIRouter, Depends, Query

from app.api.routes.triage import get_triage_service
from app.core.config import Settings, get_settings
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.evaluation import EvaluationRunRequest, EvaluationSummaryResponse
from app.services.evaluation_service import get_latest_or_run_evaluation, run_evaluation
from app.services.triage_service import TriageService

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


@router.get("/results", response_model=EvaluationSummaryResponse)
async def get_evaluation_results(
    manual_minutes_per_ticket: float | None = Query(default=None, ge=0.1, le=120.0),
    assisted_minutes_per_ticket: float | None = Query(default=None, ge=0.0, le=120.0),
    current_user: User = Depends(get_current_user),
    service: TriageService = Depends(get_triage_service),
    settings: Settings = Depends(get_settings),
) -> EvaluationSummaryResponse:
    """Return the latest evaluation summary or compute it on request."""
    return await get_latest_or_run_evaluation(
        triage_service=service,
        settings=settings,
        manual_minutes_per_ticket=manual_minutes_per_ticket,
        assisted_minutes_per_ticket=assisted_minutes_per_ticket,
    )


@router.post("/run", response_model=EvaluationSummaryResponse)
async def run_evaluation_endpoint(
    payload: EvaluationRunRequest | None = None,
    current_user: User = Depends(get_current_user),
    service: TriageService = Depends(get_triage_service),
    settings: Settings = Depends(get_settings),
) -> EvaluationSummaryResponse:
    """Run triage evaluation across the labeled dataset."""
    request = payload or EvaluationRunRequest()
    return await run_evaluation(
        triage_service=service,
        settings=settings,
        manual_minutes_per_ticket=request.manual_minutes_per_ticket,
        assisted_minutes_per_ticket=request.assisted_minutes_per_ticket,
    )
