from pydantic import BaseModel

from app.schemas.triage import TicketTopic, TicketUrgency


class SampleTicket(BaseModel):
    """Synthetic labeled sample ticket used for demo and evaluation."""

    id: str
    ticket_text: str
    expected_topic: TicketTopic
    expected_urgency: TicketUrgency
    expected_human_review: bool = False


class SampleTicketsResponse(BaseModel):
    """Response payload listing sample tickets."""

    total: int
    tickets: list[SampleTicket]
    dataset_note: str
