from collections.abc import Callable

from fastapi import Depends, HTTPException, status

from app.core.security import get_current_user
from app.models.user import User
from app.schemas.auth import UserRole


def require_active_user(current_user: User = Depends(get_current_user)) -> User:
    """Verify the authenticated user account is active."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "ACCOUNT_DISABLED",
                "message": "This account is disabled. Contact an administrator.",
            },
        )
    return current_user


def require_role(*allowed_roles: str | UserRole) -> Callable[..., User]:
    """Build a FastAPI dependency enforcing that the user has one of allowed_roles."""
    normalized_roles = {
        role.value if isinstance(role, UserRole) else str(role).strip().lower()
        for role in allowed_roles
    }

    def role_checker(current_user: User = Depends(require_active_user)) -> User:
        if current_user.role not in normalized_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "INSUFFICIENT_PERMISSIONS",
                    "message": "You do not have permission to access this resource.",
                },
            )
        return current_user

    return role_checker


require_admin = require_role(UserRole.ADMIN)
