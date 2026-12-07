from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import math
import secrets

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.email_verification_otp import EmailVerificationOTP
from app.models.user import User


class InvalidOrExpiredOTPError(Exception):
    """Raised when an OTP is invalid, expired, consumed, or missing."""


class OTPAttemptsExceededError(Exception):
    """Raised when the maximum failed verification attempts for an OTP is reached."""


class OTPResendCooldownError(Exception):
    """Raised when a resend request happens before the cooldown expires."""

    def __init__(self, retry_after_seconds: int) -> None:
        self.retry_after_seconds = retry_after_seconds
        super().__init__(
            f"Please wait {retry_after_seconds} seconds before requesting another code."
        )


class OTPHourlyLimitError(Exception):
    """Raised when too many OTPs have been issued for an account in one hour."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def generate_numeric_otp() -> str:
    """Generate a cryptographically secure 6-digit numeric OTP (preserving leading zeroes)."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(user_id: str, otp: str, settings: Settings) -> str:
    """Compute a keyed HMAC-SHA256 digest of the OTP bound to the user ID."""
    secret = settings.get_otp_hash_secret().encode("utf-8")
    payload = f"{user_id}:{otp}".encode("utf-8")
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def verify_otp_digest(
    user_id: str,
    otp: str,
    expected_hash: str,
    settings: Settings,
) -> bool:
    """Constant-time verification of a submitted OTP against its stored HMAC digest."""
    candidate_hash = hash_otp(user_id=user_id, otp=otp, settings=settings)
    return hmac.compare_digest(candidate_hash, expected_hash)


def _invalidate_active_otps(db: Session, user_id: str, now: datetime) -> None:
    """Invalidate all unconsumed, non-invalidated OTPs for a user."""
    db.execute(
        update(EmailVerificationOTP)
        .where(
            EmailVerificationOTP.user_id == user_id,
            EmailVerificationOTP.consumed_at.is_(None),
            EmailVerificationOTP.invalidated_at.is_(None),
        )
        .values(invalidated_at=now)
    )


def issue_verification_otp(
    db: Session,
    user: User,
    settings: Settings,
    now: datetime | None = None,
    enforce_limits: bool = True,
) -> tuple[EmailVerificationOTP, str]:
    """Generate, hash, and store a new OTP while enforcing cooldown and hourly caps."""
    current_time = _ensure_utc(now) if now is not None else _utc_now()

    if enforce_limits:
        latest = db.scalar(
            select(EmailVerificationOTP)
            .where(EmailVerificationOTP.user_id == user.id)
            .order_by(
                EmailVerificationOTP.last_sent_at.desc(),
                EmailVerificationOTP.created_at.desc(),
            )
            .limit(1)
        )
        if latest is not None:
            elapsed = (current_time - _ensure_utc(latest.last_sent_at)).total_seconds()
            if elapsed < settings.otp_resend_cooldown_seconds:
                remaining = max(1, math.ceil(settings.otp_resend_cooldown_seconds - elapsed))
                raise OTPResendCooldownError(retry_after_seconds=remaining)

        one_hour_ago = current_time - timedelta(hours=1)
        hourly_count = (
            db.scalar(
                select(func.count())
                .select_from(EmailVerificationOTP)
                .where(
                    EmailVerificationOTP.user_id == user.id,
                    EmailVerificationOTP.created_at >= one_hour_ago,
                )
            )
            or 0
        )
        if hourly_count >= settings.otp_max_sends_per_hour:
            raise OTPHourlyLimitError(
                "Too many verification code requests. Please try again later."
            )

    _invalidate_active_otps(db, user.id, current_time)

    raw_otp = generate_numeric_otp()
    record = EmailVerificationOTP(
        user_id=user.id,
        code_hash=hash_otp(user_id=user.id, otp=raw_otp, settings=settings),
        created_at=current_time,
        expires_at=current_time + timedelta(minutes=settings.otp_expiry_minutes),
        last_sent_at=current_time,
        attempt_count=0,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record, raw_otp


def verify_user_email_otp(
    db: Session,
    email: str,
    otp: str,
    settings: Settings,
    now: datetime | None = None,
) -> User:
    """Validate an OTP and atomically mark the user's email verified."""
    current_time = _ensure_utc(now) if now is not None else _utc_now()
    normalized_email = email.strip().lower()

    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or user.is_verified:
        raise InvalidOrExpiredOTPError(
            "The code is invalid or has expired. Request a new code and try again."
        )

    record = db.scalar(
        select(EmailVerificationOTP)
        .where(
            EmailVerificationOTP.user_id == user.id,
            EmailVerificationOTP.consumed_at.is_(None),
            EmailVerificationOTP.invalidated_at.is_(None),
        )
        .order_by(
            EmailVerificationOTP.created_at.desc(),
            EmailVerificationOTP.id.desc(),
        )
        .limit(1)
    )
    if record is None:
        raise InvalidOrExpiredOTPError(
            "The code is invalid or has expired. Request a new code and try again."
        )

    if current_time >= _ensure_utc(record.expires_at):
        record.invalidated_at = current_time
        db.commit()
        raise InvalidOrExpiredOTPError(
            "The code is invalid or has expired. Request a new code and try again."
        )

    if record.attempt_count >= settings.otp_max_attempts:
        record.invalidated_at = current_time
        db.commit()
        raise OTPAttemptsExceededError(
            "Too many failed verification attempts. Request a new code and try again."
        )

    if not verify_otp_digest(
        user_id=user.id,
        otp=otp,
        expected_hash=record.code_hash,
        settings=settings,
    ):
        record.attempt_count += 1
        if record.attempt_count >= settings.otp_max_attempts:
            record.invalidated_at = current_time
            db.commit()
            raise OTPAttemptsExceededError(
                "Too many failed verification attempts. Request a new code and try again."
            )
        db.commit()
        raise InvalidOrExpiredOTPError(
            "The code is invalid or has expired. Request a new code and try again."
        )

    # Mark user verified and consume OTP atomically in a single transaction
    user.is_verified = True
    user.verified_at = current_time
    record.consumed_at = current_time
    db.execute(
        update(EmailVerificationOTP)
        .where(
            EmailVerificationOTP.user_id == user.id,
            EmailVerificationOTP.id != record.id,
            EmailVerificationOTP.consumed_at.is_(None),
            EmailVerificationOTP.invalidated_at.is_(None),
        )
        .values(invalidated_at=current_time)
    )
    db.commit()
    db.refresh(user)
    return user
