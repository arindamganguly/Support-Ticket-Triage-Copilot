"""Idempotent CLI for provisioning or promoting the initial Admin user."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
from typing import Callable, Sequence

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import ENV_FILE, get_settings
from app.core.security import hash_password
from app.db.session import get_session_factory
from app.models.user import User
from app.schemas.auth import RegisterRequest, UserRole


class AdminProvisioningError(Exception):
    """Raised when admin provisioning arguments or state are invalid."""


@dataclass(frozen=True)
class ProvisionResult:
    """Outcome summary for an admin provisioning invocation."""

    action: str  # "created" | "promoted" | "unchanged"
    email: str
    message: str


def _read_env_file_values(env_path: Path) -> dict[str, str]:
    """Read simple KEY=VALUE pairs from a .env file without mutating os.environ."""
    if not env_path.exists():
        return {}

    values: dict[str, str] = {}
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def _resolve_admin_env_vars(env_path: Path = ENV_FILE) -> tuple[str, str, str]:
    """Resolve ADMIN_NAME, ADMIN_EMAIL, and ADMIN_PASSWORD from env or backend/.env."""
    file_values = _read_env_file_values(env_path)
    name = (os.environ.get("ADMIN_NAME") or file_values.get("ADMIN_NAME") or "").strip()
    email = (os.environ.get("ADMIN_EMAIL") or file_values.get("ADMIN_EMAIL") or "").strip()
    password = os.environ.get("ADMIN_PASSWORD") or file_values.get("ADMIN_PASSWORD") or ""
    return name, email, password


def provision_admin_by_email(db: Session, *, email: str) -> ProvisionResult:
    """Promote an existing verified active user to the Admin role idempotently."""
    normalized_email = email.strip().lower()
    if not normalized_email:
        raise AdminProvisioningError("An email address is required.")

    user = db.scalar(select(User).where(func.lower(User.email) == normalized_email))
    if user is None:
        raise AdminProvisioningError(
            f"No user found with email '{normalized_email}'. Register and verify the user first, or use --from-env."
        )

    if not user.is_verified:
        raise AdminProvisioningError(
            f"User '{normalized_email}' is not email-verified yet. Complete OTP verification before promoting to Admin."
        )

    if not user.is_active:
        raise AdminProvisioningError(
            f"User '{normalized_email}' is disabled. Reactivate the account before promoting to Admin."
        )

    if user.role == UserRole.ADMIN.value:
        return ProvisionResult(
            action="unchanged",
            email=user.email,
            message=f"User '{user.email}' is already an active admin (no changes made).",
        )

    user.role = UserRole.ADMIN.value
    db.commit()
    db.refresh(user)
    return ProvisionResult(
        action="promoted",
        email=user.email,
        message=f"Promoted verified user '{user.email}' to role 'admin'.",
    )


def provision_admin_from_values(
    db: Session,
    *,
    name: str,
    email: str,
    password: str,
) -> ProvisionResult:
    """Create or ensure an initial Admin account idempotently without duplicates."""
    if not name or not email or not password:
        raise AdminProvisioningError(
            "ADMIN_NAME, ADMIN_EMAIL, and ADMIN_PASSWORD must all be set for --from-env provisioning."
        )

    try:
        validated = RegisterRequest(name=name, email=email, password=password)
    except ValidationError as exc:
        first_error = exc.errors()[0].get("msg", "Invalid admin provisioning values.")
        raise AdminProvisioningError(f"Invalid admin credentials: {first_error}") from exc

    existing_user = db.scalar(
        select(User).where(func.lower(User.email) == validated.email)
    )
    if existing_user is not None:
        if existing_user.role == UserRole.ADMIN.value:
            if not existing_user.is_verified or not existing_user.is_active:
                raise AdminProvisioningError(
                    f"Admin user '{existing_user.email}' exists but is disabled or unverified."
                )
            return ProvisionResult(
                action="unchanged",
                email=existing_user.email,
                message=f"Admin user '{existing_user.email}' already exists (no changes made).",
            )
        raise AdminProvisioningError(
            f"User '{existing_user.email}' already exists with role '{existing_user.role}'. "
            "Use --email to promote an existing verified user instead."
        )

    active_admin_count = db.scalar(
        select(func.count(User.id)).where(
            User.role == UserRole.ADMIN.value,
            User.is_active.is_(True),
        )
    ) or 0
    if active_admin_count > 0:
        return ProvisionResult(
            action="unchanged",
            email=validated.email,
            message="An active admin account already exists; skipping initial admin bootstrap.",
        )

    now = datetime.now(timezone.utc)
    admin_user = User(
        name=validated.name,
        email=validated.email,
        password_hash=hash_password(validated.password),
        role=UserRole.ADMIN.value,
        is_active=True,
        is_verified=True,
        verified_at=now,
    )
    db.add(admin_user)
    db.commit()
    db.refresh(admin_user)
    return ProvisionResult(
        action="created",
        email=admin_user.email,
        message=f"Created initial verified admin account '{admin_user.email}'.",
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Provision or promote the initial Admin user safely and idempotently."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--email",
        help="Promote an existing verified active user account to Admin.",
    )
    mode.add_argument(
        "--from-env",
        action="store_true",
        help="Create the initial verified Admin using ADMIN_NAME, ADMIN_EMAIL, and ADMIN_PASSWORD.",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    session_factory: sessionmaker[Session] | None = None,
    env_resolver: Callable[[], tuple[str, str, str]] = _resolve_admin_env_vars,
) -> int:
    """CLI entrypoint returning process exit code (0 on success, 1 on failure)."""
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    factory = session_factory or get_session_factory(get_settings().sqlalchemy_database_url)
    with factory() as db:
        try:
            if args.email:
                result = provision_admin_by_email(db, email=args.email)
            else:
                name, email, password = env_resolver()
                result = provision_admin_from_values(
                    db,
                    name=name,
                    email=email,
                    password=password,
                )
        except AdminProvisioningError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    print(result.message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
