from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_dummy_password, verify_password
from app.models.user import User
from app.schemas.auth import UserRole


class EmailAlreadyExistsError(Exception):
    """Raised when registering with an email that is already taken."""


def normalize_email(email: str) -> str:
    """Normalize an email address for case-insensitive lookup and storage."""
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> User | None:
    """Find a user by normalized email address."""
    normalized = normalize_email(email)
    return db.scalar(select(User).where(User.email == normalized))


def register_user(db: Session, name: str, email: str, password: str) -> User:
    """Create a new user account with an Argon2id password hash."""
    normalized = normalize_email(email)
    existing = get_user_by_email(db, normalized)
    if existing is not None:
        raise EmailAlreadyExistsError("An account with this email is already registered.")

    user = User(
        name=name,
        email=normalized,
        password_hash=hash_password(password),
        role=UserRole.AGENT.value,
        is_active=True,
        is_verified=False,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise EmailAlreadyExistsError(
            "An account with this email is already registered."
        ) from exc

    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    """Validate credentials against the stored Argon2id hash."""
    user = get_user_by_email(db, email)
    if user is None:
        verify_dummy_password(password)
        return None

    if not verify_password(password, user.password_hash):
        return None

    return user
