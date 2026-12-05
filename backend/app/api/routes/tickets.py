from fastapi import APIRouter

from app.schemas.ticket import SampleTicketsResponse
from app.services.evaluation_service import load_sample_tickets

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.get("/samples", response_model=SampleTicketsResponse)
async def get_sample_tickets() -> SampleTicketsResponse:
    """Return synthetic sample tickets and their expected labels."""
    tickets = load_sample_tickets()
    return SampleTicketsResponse(
        total=len(tickets),
        tickets=tickets,
        dataset_note=(
            "Synthetic dataset created for demonstration and MVP evaluation only; "
            "contains no real customer data."
        ),
    )
