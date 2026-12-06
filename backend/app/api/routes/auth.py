from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import (
    clear_auth_cookies,
    create_access_token,
    generate_csrf_token,
    get_client_ip,
    get_current_user,
    login_rate_limiter,
    set_auth_cookies,
    verify_csrf,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthMeResponse,
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    RegisterRequest,
    RegisterResponse,
    UserPublic,
)
from app.services.auth_service import (
    EmailAlreadyExistsError,
    authenticate_user,
    normalize_email,
    register_user,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_public_user(user: User) -> UserPublic:
    return UserPublic(id=user.id, name=user.name, email=user.email)


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> RegisterResponse:
    """Register a new user account with a securely hashed password."""
    try:
        user = register_user(
            db=db,
            name=payload.name,
            email=payload.email,
            password=payload.password,
        )
    except EmailAlreadyExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc

    return RegisterResponse(
        message="Account created successfully.",
        user=_to_public_user(user),
    )


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LoginResponse:
    """Authenticate a user and set an HttpOnly signed session cookie."""
    normalized_email = normalize_email(payload.email)
    rate_key = f"{get_client_ip(request)}:{normalized_email}"
    login_rate_limiter.check_allowed(
        key=rate_key,
        max_attempts=settings.login_rate_limit_attempts,
        window_seconds=settings.login_rate_limit_window_seconds,
    )

    try:
        user = authenticate_user(db=db, email=normalized_email, password=payload.password)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc

    if user is None:
        login_rate_limiter.record_failure(
            key=rate_key,
            window_seconds=settings.login_rate_limit_window_seconds,
        )
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
        )

    login_rate_limiter.reset(rate_key)
    try:
        access_token = create_access_token(user_id=user.id, email=user.email, settings=settings)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail="Server authentication configuration is incomplete.",
        ) from exc

    csrf_token = generate_csrf_token()
    set_auth_cookies(
        response=response,
        access_token=access_token,
        csrf_token=csrf_token,
        settings=settings,
    )
    return LoginResponse(
        message="Login successful.",
        user=_to_public_user(user),
        csrf_token=csrf_token,
    )


@router.post("/logout", response_model=LogoutResponse)
def logout(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
) -> LogoutResponse:
    """Clear the authentication and CSRF cookies to log the user out."""
    verify_csrf(request, settings)
    clear_auth_cookies(response=response, settings=settings)
    return LogoutResponse(message="Logged out successfully.")


@router.get("/me", response_model=AuthMeResponse)
def get_me(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> AuthMeResponse:
    """Return the currently authenticated user profile."""
    csrf_token = request.cookies.get(settings.csrf_cookie_name) or generate_csrf_token()
    if request.cookies.get(settings.csrf_cookie_name) != csrf_token:
        response.set_cookie(
            key=settings.csrf_cookie_name,
            value=csrf_token,
            httponly=False,
            secure=settings.cookie_secure,
            samesite=settings.cookie_samesite,
            domain=settings.cookie_domain,
            path="/",
            max_age=settings.access_token_expire_minutes * 60,
        )
    return AuthMeResponse(user=_to_public_user(current_user), csrf_token=csrf_token)
