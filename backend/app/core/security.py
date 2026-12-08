from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import hmac
import secrets
import time
from typing import Any
from urllib.parse import urlparse

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, Response
import jwt
from jwt import InvalidTokenError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models.user import User

_password_hasher = PasswordHasher()
# Pre-computed dummy hash so missing-user login checks take comparable time.
_DUMMY_PASSWORD_HASH = _password_hasher.hash("dummy-timing-guard-password")
_SAFE_HTTP_METHODS = {"GET", "HEAD", "OPTIONS"}


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


def verify_dummy_password(plain_password: str) -> None:
    """Run Argon2id verification against a dummy hash when user lookup misses."""
    verify_password(plain_password, _DUMMY_PASSWORD_HASH)


def create_access_token(user_id: str, email: str, settings: Settings) -> str:
    """Create a signed HS256 session JWT for an authenticated user."""
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {
        "sub": user_id,
        "email": email,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
    }
    return jwt.encode(payload, settings.get_auth_secret(), algorithm="HS256")


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Decode and validate a signed session JWT."""
    payload = jwt.decode(
        token,
        settings.get_auth_secret(),
        algorithms=["HS256"],
        options={"require": ["sub", "exp", "iat"]},
    )
    if payload.get("type") != "access" or not isinstance(payload.get("sub"), str):
        raise InvalidTokenError("Invalid token payload.")
    return payload


def generate_csrf_token() -> str:
    """Generate a cryptographically random CSRF token."""
    return secrets.token_urlsafe(32)


def set_auth_cookies(
    response: Response,
    access_token: str,
    csrf_token: str,
    settings: Settings,
) -> None:
    """Set the HttpOnly session cookie and companion CSRF token cookie."""
    max_age = settings.access_token_expire_minutes * 60
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=access_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        domain=settings.cookie_domain,
        path="/",
        max_age=max_age,
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        domain=settings.cookie_domain,
        path="/",
        max_age=max_age,
    )


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    """Clear the session and CSRF cookies using matching cookie attributes."""
    response.delete_cookie(
        key=settings.auth_cookie_name,
        path="/",
        domain=settings.cookie_domain,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        httponly=True,
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        path="/",
        domain=settings.cookie_domain,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        httponly=False,
    )


def _extract_request_origin(request: Request) -> str | None:
    origin = request.headers.get("origin")
    if origin:
        return origin.strip().rstrip("/")
    referer = request.headers.get("referer")
    if referer:
        parsed = urlparse(referer)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
    return None


def verify_csrf(request: Request, settings: Settings) -> None:
    """Protect cookie-authenticated state-changing requests against CSRF."""
    if request.method.upper() in _SAFE_HTTP_METHODS:
        return

    request_origin = _extract_request_origin(request)
    if request_origin is not None and request_origin not in settings.cors_origins:
        raise HTTPException(
            status_code=403,
            detail="Cross-origin state-changing request rejected.",
        )

    has_session_cookie = bool(request.cookies.get(settings.auth_cookie_name))
    csrf_cookie = request.cookies.get(settings.csrf_cookie_name)
    csrf_header = request.headers.get("x-csrf-token")

    # Enforce double-submit CSRF token validation on browser requests (Origin present)
    # or whenever a client supplies X-CSRF-Token.
    if has_session_cookie and (request_origin is not None or csrf_header is not None):
        if (
            not csrf_cookie
            or not csrf_header
            or not hmac.compare_digest(csrf_cookie, csrf_header)
        ):
            raise HTTPException(
                status_code=403,
                detail="CSRF validation failed.",
            )


class LoginRateLimiter:
    """Simple sliding-window in-memory rate limiter for auth endpoints."""

    def __init__(self) -> None:
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str, window_seconds: int, now: float) -> deque[float]:
        bucket = self._failures[key]
        cutoff = now - window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        return bucket

    def check_allowed(
        self,
        key: str,
        max_attempts: int,
        window_seconds: int,
        detail: str = "Too many login attempts. Please wait a minute and try again.",
    ) -> None:
        now = time.monotonic()
        bucket = self._prune(key, window_seconds, now)
        if len(bucket) >= max_attempts:
            raise HTTPException(
                status_code=429,
                detail=detail,
                headers={"Retry-After": str(window_seconds)},
            )

    def record_failure(self, key: str, window_seconds: int) -> None:
        now = time.monotonic()
        bucket = self._prune(key, window_seconds, now)
        bucket.append(now)

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)

    def clear_all(self) -> None:
        self._failures.clear()


login_rate_limiter = LoginRateLimiter()
resend_ip_rate_limiter = LoginRateLimiter()


def get_client_ip(request: Request) -> str:
    """Return client IP address for rate-limiting purposes."""
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Resolve and validate the currently authenticated user from the HttpOnly cookie."""
    verify_csrf(request, settings)

    token = request.cookies.get(settings.auth_cookie_name)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required.")

    try:
        payload = decode_access_token(token, settings)
    except (InvalidTokenError, RuntimeError) as exc:
        raise HTTPException(status_code=401, detail="Authentication required.") from exc

    user_id = payload["sub"]
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required.")

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "ACCOUNT_DISABLED",
                "message": "This account is disabled. Contact an administrator.",
            },
        )

    if not user.is_verified:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "EMAIL_NOT_VERIFIED",
                "message": "Verify your email address before accessing this resource.",
            },
        )

    return user
