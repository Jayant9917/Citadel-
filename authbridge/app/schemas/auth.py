from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, SecretStr, StringConstraints, field_validator


class LoginRequest(BaseModel):
    email: EmailStr
    password: SecretStr = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, email: str) -> str:
        normalized = email.casefold()
        if len(normalized) > 255:
            raise ValueError("Email must be at most 255 characters")
        return normalized


class RegisterRequest(LoginRequest):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]


class RegisterResponse(BaseModel):
    message: str
    email: EmailStr


class LoginResponse(BaseModel):
    name: str
    email: EmailStr


class CurrentUserResponse(LoginResponse):
    id: UUID
