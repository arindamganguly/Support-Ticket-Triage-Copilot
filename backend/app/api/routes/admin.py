from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.permissions import require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.admin import (
    AdminOverviewResponse,
    AdminTicketsListResponse,
    AdminUserActionResponse,
    AdminUsersListResponse,
    UpdateUserRoleRequest,
    UpdateUserStatusRequest,
)
from app.schemas.assignment import (
    AgentWorkloadListResponse,
    AssignTicketRequest,
    AssignTicketResponse,
    AssignmentFilter,
    TicketAssignmentHistoryResponse,
)
from app.schemas.sla import AdminSLASummaryResponse
from app.schemas.triage import TicketStatus, TicketUrgency
from app.services.admin_service import (
    AdminActionRejectedError,
    UserNotFoundError,
    get_admin_overview,
    list_users_paginated,
    update_user_role,
    update_user_status,
)
from app.services.escalation_service import evaluate_and_escalate_tickets
from app.services.sla_service import get_admin_sla_summary
from app.services.ticket_assignment_service import (
    AssignmentConflictError,
    InvalidAssignmentTargetError,
    TargetAgentNotFoundError,
    TicketNotFoundError,
    assign_ticket_to_agent,
    get_all_agents_workload,
    get_ticket_assignment_history,
    list_admin_tickets_filtered,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview", response_model=AdminOverviewResponse)
def admin_overview(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminOverviewResponse:
    """Return user and ticket totals for the Admin dashboard."""
    try:
        return get_admin_overview(db=db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.get("/users", response_model=AdminUsersListResponse)
def list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUsersListResponse:
    """List registered users with pagination (Admin only)."""
    try:
        return list_users_paginated(db=db, page=page, page_size=page_size)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.patch("/users/{user_id}/role", response_model=AdminUserActionResponse)
def change_user_role(
    user_id: str,
    payload: UpdateUserRoleRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUserActionResponse:
    """Change a user's role between 'admin' and 'agent' (Admin only)."""
    try:
        updated = update_user_role(
            db=db,
            target_user_id=user_id,
            new_role=payload.role,
            acting_admin=current_admin,
        )
    except UserNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AdminActionRejectedError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc

    return AdminUserActionResponse(
        message=f"Updated role for {updated.email} to {updated.role}.",
        user=updated,
    )


@router.patch("/users/{user_id}/status", response_model=AdminUserActionResponse)
def change_user_status(
    user_id: str,
    payload: UpdateUserStatusRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUserActionResponse:
    """Activate or deactivate a user account (Admin only)."""
    try:
        updated = update_user_status(
            db=db,
            target_user_id=user_id,
            is_active=payload.is_active,
            acting_admin=current_admin,
        )
    except UserNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AdminActionRejectedError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc

    state_label = "activated" if updated.is_active else "disabled"
    return AdminUserActionResponse(
        message=f"Account for {updated.email} has been {state_label}.",
        user=updated,
    )


@router.get("/tickets", response_model=AdminTicketsListResponse)
def list_all_tickets(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    assignment: AssignmentFilter = Query(default=AssignmentFilter.ALL),
    status: TicketStatus | None = Query(default=None),
    urgency: TicketUrgency | None = Query(default=None),
    assigned_to_id: str | None = Query(default=None, max_length=36),
    search: str | None = Query(default=None, max_length=200),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminTicketsListResponse:
    """List saved tickets across all users with assignment/status filters and search (Admin only)."""
    try:
        return list_admin_tickets_filtered(
            db=db,
            page=page,
            page_size=page_size,
            assignment=assignment,
            status=status,
            urgency=urgency,
            assigned_to_id=assigned_to_id,
            search=search,
        )
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.get("/agents/workload", response_model=AgentWorkloadListResponse)
def list_agents_workload(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AgentWorkloadListResponse:
    """Return active verified Agents and their database-aggregated workload counts (Admin only)."""
    try:
        return get_all_agents_workload(db=db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


def _perform_ticket_assignment(
    ticket_id: str,
    payload: AssignTicketRequest,
    current_admin: User,
    db: Session,
) -> AssignTicketResponse:
    check_expected = "expected_assigned_to_id" in payload.model_fields_set
    try:
        return assign_ticket_to_agent(
            db=db,
            ticket_id=ticket_id,
            agent_id=payload.agent_id,
            acting_admin=current_admin,
            expected_assigned_to_id=payload.expected_assigned_to_id,
            check_expected=check_expected,
        )
    except (TicketNotFoundError, TargetAgentNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except AssignmentConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except InvalidAssignmentTargetError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.post("/tickets/{ticket_id}/assign", response_model=AssignTicketResponse)
def assign_ticket(
    ticket_id: str,
    payload: AssignTicketRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AssignTicketResponse:
    """Assign or reassign a ticket to an active verified Agent (Admin only)."""
    return _perform_ticket_assignment(ticket_id, payload, current_admin, db)


@router.post("/tickets/{ticket_id}/reassign", response_model=AssignTicketResponse)
def reassign_ticket(
    ticket_id: str,
    payload: AssignTicketRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AssignTicketResponse:
    """Reassign an open ticket to an active verified Agent (Admin only)."""
    return _perform_ticket_assignment(ticket_id, payload, current_admin, db)


@router.get(
    "/tickets/{ticket_id}/assignments",
    response_model=TicketAssignmentHistoryResponse,
)
def ticket_assignment_history(
    ticket_id: str,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> TicketAssignmentHistoryResponse:
    """Return assignment history records for a ticket (Admin only)."""
    try:
        return get_ticket_assignment_history(db=db, ticket_id=ticket_id)
    except TicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.get("/sla/summary", response_model=AdminSLASummaryResponse)
def admin_sla_summary(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminSLASummaryResponse:
    """Return real database-backed SLA summary counts (Admin only)."""
    try:
        return get_admin_sla_summary(db=db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc


@router.post("/sla/check")
def trigger_admin_sla_check(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Run one backend SLA escalation evaluation cycle immediately (Admin only)."""
    try:
        summary = evaluate_and_escalate_tickets(db=db)
        return {
            "evaluated_tickets": summary.evaluated_tickets,
            "events_created": summary.events_created,
            "notifications_created": summary.notifications_created,
            "failed_tickets": summary.failed_tickets,
        }
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc
