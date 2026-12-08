import logging
import math

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.models.user import User
from app.schemas.admin import (
    AdminOverviewResponse,
    AdminTicketItem,
    AdminTicketsListResponse,
    AdminUserItem,
    AdminUsersListResponse,
)
from app.schemas.auth import UserRole
from app.schemas.triage import TicketTopic, TicketUrgency
from app.services.ticket_history_service import _ensure_utc, build_ticket_preview

logger = logging.getLogger("app.security")


class UserNotFoundError(Exception):
    """Raised when a target user ID does not exist."""


class AdminActionRejectedError(Exception):
    """Raised when an Admin action violates a safety invariant."""


def _to_admin_user_item(user: User) -> AdminUserItem:
    return AdminUserItem(
        id=user.id,
        name=user.name,
        email=user.email,
        role=UserRole(user.role),
        is_verified=user.is_verified,
        is_active=user.is_active,
        created_at=_ensure_utc(user.created_at),
        updated_at=_ensure_utc(user.updated_at),
    )


def _count_active_admins(db: Session) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(User)
            .where(
                User.role == UserRole.ADMIN.value,
                User.is_active.is_(True),
            )
        )
        or 0
    )


def get_admin_overview(db: Session) -> AdminOverviewResponse:
    """Compute user and ticket counts for the Admin dashboard."""
    total_users = db.scalar(select(func.count()).select_from(User)) or 0
    admin_count = (
        db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == UserRole.ADMIN.value)
        )
        or 0
    )
    agent_count = (
        db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.role == UserRole.AGENT.value)
        )
        or 0
    )
    active_users = (
        db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.is_active.is_(True))
        )
        or 0
    )
    disabled_users = total_users - active_users
    total_tickets = db.scalar(select(func.count()).select_from(Ticket)) or 0

    return AdminOverviewResponse(
        total_users=total_users,
        admin_count=admin_count,
        agent_count=agent_count,
        active_users=active_users,
        disabled_users=disabled_users,
        total_tickets=total_tickets,
    )


def list_users_paginated(
    db: Session,
    page: int = 1,
    page_size: int = 10,
) -> AdminUsersListResponse:
    """Return a paginated list of users ordered newest first without sensitive fields."""
    total = db.scalar(select(func.count()).select_from(User)) or 0
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    rows = db.scalars(
        select(User)
        .order_by(User.created_at.desc(), User.id.desc())
        .offset(offset)
        .limit(page_size)
    ).all()

    return AdminUsersListResponse(
        items=[_to_admin_user_item(user) for user in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def update_user_role(
    db: Session,
    target_user_id: str,
    new_role: UserRole,
    acting_admin: User,
) -> AdminUserItem:
    """Update a user's role while protecting the last active administrator."""
    target = db.get(User, target_user_id)
    if target is None:
        raise UserNotFoundError(f"User '{target_user_id}' was not found.")

    if target.role == UserRole.ADMIN.value and new_role == UserRole.AGENT and target.is_active:
        if _count_active_admins(db) <= 1:
            raise AdminActionRejectedError(
                "Cannot demote the last active administrator."
            )

    previous_role = target.role
    target.role = new_role.value
    db.commit()
    db.refresh(target)

    logger.info(
        "Admin role change: actor_id=%s target_user_id=%s previous_role=%s new_role=%s",
        acting_admin.id,
        target.id,
        previous_role,
        target.role,
    )
    return _to_admin_user_item(target)


def update_user_status(
    db: Session,
    target_user_id: str,
    is_active: bool,
    acting_admin: User,
) -> AdminUserItem:
    """Activate or deactivate a user account while preventing admin lockout."""
    target = db.get(User, target_user_id)
    if target is None:
        raise UserNotFoundError(f"User '{target_user_id}' was not found.")

    if not is_active:
        if target.id == acting_admin.id:
            raise AdminActionRejectedError(
                "You cannot disable your own administrator account."
            )
        if target.role == UserRole.ADMIN.value and target.is_active:
            if _count_active_admins(db) <= 1:
                raise AdminActionRejectedError(
                    "Cannot disable the last active administrator."
                )

    previous_status = target.is_active
    target.is_active = is_active
    db.commit()
    db.refresh(target)

    logger.info(
        "Admin status change: actor_id=%s target_user_id=%s previous_active=%s new_active=%s",
        acting_admin.id,
        target.id,
        previous_status,
        target.is_active,
    )
    return _to_admin_user_item(target)


def list_all_tickets_paginated(
    db: Session,
    page: int = 1,
    page_size: int = 10,
) -> AdminTicketsListResponse:
    """Return all saved tickets across all users, newest first, for Admin oversight."""
    total = db.scalar(select(func.count()).select_from(Ticket)) or 0
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    offset = (page - 1) * page_size

    rows = db.execute(
        select(Ticket, User.name, User.email)
        .outerjoin(User, Ticket.user_id == User.id)
        .order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .offset(offset)
        .limit(page_size)
    ).all()

    items = [
        AdminTicketItem(
            ticket_id=ticket.id,
            ticket_preview=build_ticket_preview(ticket.ticket_text),
            topic=TicketTopic(ticket.topic),
            urgency=TicketUrgency(ticket.urgency),
            priority_score=ticket.priority_score,
            confidence=ticket.confidence,
            human_review_required=ticket.human_review_required,
            provider=ticket.provider,
            used_fallback=ticket.used_fallback,
            created_at=_ensure_utc(ticket.created_at),
            owner_id=ticket.user_id,
            owner_name=owner_name,
            owner_email=owner_email,
        )
        for ticket, owner_name, owner_email in rows
    ]

    return AdminTicketsListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )
