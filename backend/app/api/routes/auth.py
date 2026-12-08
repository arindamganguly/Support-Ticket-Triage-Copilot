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
    resend_ip_rate_limiter,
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
    ResendOTPRequest,
    ResendOTPResponse,
    UserPublic,
    UserRole,
    VerifyEmailRequest,
    VerifyEmailResponse,
)
from app.services.auth_service import (
    EmailAlreadyExistsError,
    authenticate_user,
    get_user_by_email,
    normalize_email,
    register_user,
)
from app.services.email_service import EmailDeliveryError, EmailService, SMTPEmailService
from app.services.otp_service import (
    InvalidOrExpiredOTPError,
    OTPAttemptsExceededError,
    OTPHourlyLimitError,
    OTPResendCooldownError,
    issue_verification_otp,
    verify_user_email_otp,
)

router = APIRouter(prefix="/auth", tags=["auth"])

_GENERIC_RESEND_MESSAGE = (
    "If the account can receive a verification code, a new code will be sent."
)


def get_email_service(settings: Settings = Depends(get_settings)) -> EmailService:
    """Dependency providing the configured transactional email service."""
    return SMTPEmailService(settings=settings)


def _to_public_user(user: User) -> UserPublic:
    return UserPublic(
        id=user.id,
        name=user.name,
        email=user.email,
        role=UserRole(user.role),
        is_active=user.is_active,
        is_verified=user.is_verified,
    )


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    email_service: EmailService = Depends(get_email_service),
) -> RegisterResponse:
    """Register an unverified user account and send a 6-digit verification OTP."""
    try:
        user = register_user(
            db=db,
            name=payload.name,
            email=payload.email,
            password=payload.password,
        )
        _, raw_otp = issue_verification_otp(
            db=db,
            user=user,
            settings=settings,
            enforce_limits=False,
        )
    except EmailAlreadyExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail="Server verification configuration is incomplete.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc

    email_sent = True
    message = "Account created. Check your email for a verification code."
    try:
        email_service.send_verification_otp(
            to_email=user.email,
            user_name=user.name,
            otp=raw_otp,
            expiry_minutes=settings.otp_expiry_minutes,
        )
    except EmailDeliveryError:
        email_sent = False
        message = (
            "Account created, but we could not deliver the verification email right now. "
            "Use Resend code on the verification page."
        )

    return RegisterResponse(
        message=message,
        email=user.email,
        requires_verification=True,
        email_sent=email_sent,
        user=_to_public_user(user),
    )


@router.post("/verify-email", response_model=VerifyEmailResponse)
def verify_email(
    payload: VerifyEmailRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> VerifyEmailResponse:
    """Verify a user's email address with a 6-digit OTP."""
    try:
        verify_user_email_otp(
            db=db,
            email=payload.email,
            otp=payload.otp,
            settings=settings,
        )
    except OTPAttemptsExceededError as exc:
        raise HTTPException(
            status_code=429,
            detail={
                "code": "OTP_MAX_ATTEMPTS_EXCEEDED",
                "message": str(exc),
            },
        ) from exc
    except InvalidOrExpiredOTPError as exc:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "INVALID_OR_EXPIRED_OTP",
                "message": str(exc),
            },
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail="Server verification configuration is incomplete.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc

    return VerifyEmailResponse(
        message="Email verified successfully.",
        verified=True,
    )


@router.post("/resend-verification-otp", response_model=ResendOTPResponse)
def resend_verification_otp(
    payload: ResendOTPRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    email_service: EmailService = Depends(get_email_service),
) -> ResendOTPResponse:
    """Re-issue and send a verification OTP with cooldown and hourly rate limits."""
    ip_key = f"resend_ip:{get_client_ip(request)}"
    resend_ip_rate_limiter.check_allowed(
        key=ip_key,
        max_attempts=settings.otp_resend_ip_limit_per_hour,
        window_seconds=3600,
        detail="Too many verification code requests from this network. Please try again later.",
    )
    resend_ip_rate_limiter.record_failure(key=ip_key, window_seconds=3600)

    try:
        user = get_user_by_email(db=db, email=payload.email)
        if user is None or user.is_verified:
            return ResendOTPResponse(message=_GENERIC_RESEND_MESSAGE)

        _, raw_otp = issue_verification_otp(
            db=db,
            user=user,
            settings=settings,
            enforce_limits=True,
        )
    except OTPResendCooldownError as exc:
        raise HTTPException(
            status_code=429,
            detail={
                "code": "OTP_COOLDOWN",
                "message": str(exc),
            },
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc
    except OTPHourlyLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail={
                "code": "OTP_HOURLY_LIMIT_EXCEEDED",
                "message": str(exc),
            },
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail="Server verification configuration is incomplete.",
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Database unavailable. Confirm PostgreSQL is running and migrations are applied.",
        ) from exc

    try:
        email_service.send_verification_otp(
            to_email=user.email,
            user_name=user.name,
            otp=raw_otp,
            expiry_minutes=settings.otp_expiry_minutes,
        )
    except EmailDeliveryError as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to send verification email right now. Please try again shortly.",
        ) from exc

    return ResendOTPResponse(message=_GENERIC_RESEND_MESSAGE)


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LoginResponse:
    """Authenticate a verified user and set an HttpOnly signed session cookie."""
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
                "message": "Verify your email address before signing in.",
            },
        )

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
    """Return the currently authenticated, verified user profile."""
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
