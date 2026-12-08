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
from app.services.admin_service import (
    AdminActionRejectedError,
    UserNotFoundError,
    get_admin_overview,
    list_all_tickets_paginated,
    list_users_paginated,
    update_user_role,
    update_user_status,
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
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminTicketsListResponse:
    """List all saved tickets across all users with pagination (Admin only)."""
    try:
        return list_all_tickets_paginated(db=db, page=page, page_size=page_size)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc
