from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    """Payload for registering a new user account."""

    name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr = Field(..., max_length=255)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Full name is required.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Password cannot be blank.")
        return value


class LoginRequest(BaseModel):
    """Payload for logging in with email and password."""

    email: EmailStr = Field(..., max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserPublic(BaseModel):
    """Safe public representation of a user account (never includes password hash)."""

    id: str
    name: str
    email: str


class RegisterResponse(BaseModel):
    """Response returned after successful registration."""

    message: str
    user: UserPublic


class LoginResponse(BaseModel):
    """Response returned after successful login (session token is set in HttpOnly cookie)."""

    message: str
    user: UserPublic
    csrf_token: str


class LogoutResponse(BaseModel):
    """Response returned after logout."""

    message: str


class AuthMeResponse(BaseModel):
    """Response returned for the current authenticated session."""

    user: UserPublic
    csrf_token: str
