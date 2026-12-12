from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.permissions import require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.sla import (
    SLAPoliciesListResponse,
    SLAPolicyItem,
    UpdateSLAPolicyRequest,
)
from app.schemas.triage import TicketUrgency
from app.services.sla_service import (
    SLAPolicyNotFoundError,
    list_sla_policies,
    update_sla_policy,
)

router = APIRouter(prefix="/sla", tags=["sla"])


@router.get("/policies", response_model=SLAPoliciesListResponse)
def get_sla_policies(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SLAPoliciesListResponse:
    """List urgency-tier SLA policies (Admin only)."""
    try:
        return list_sla_policies(db=db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.put("/policies/{urgency}", response_model=SLAPolicyItem)
def put_sla_policy(
    urgency: TicketUrgency,
    payload: UpdateSLAPolicyRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> SLAPolicyItem:
    """Update SLA durations and warning threshold for an urgency tier (Admin only)."""
    try:
        return update_sla_policy(
            db=db,
            urgency=urgency,
            payload=payload,
            acting_admin=current_admin,
        )
    except SLAPolicyNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc
