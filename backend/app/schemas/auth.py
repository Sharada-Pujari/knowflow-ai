"""Login and user payloads."""

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

DEPARTMENTS = ("HR", "Sales", "Engineering", "Finance", "Marketing", "General")


def canonical_department(value: str) -> str:
    cleaned = value.strip()
    match = next((item for item in DEPARTMENTS if item.lower() == cleaned.lower()), None)
    if match is None:
        allowed = ", ".join(DEPARTMENTS)
        raise ValueError(f"Choose a department: {allowed}")
    return match


class RegisterRequest(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=200)
    department: str = "General"
    role: Literal["admin", "analyst", "employee"] | None = None

    @field_validator("department")
    @classmethod
    def known_department(cls, value: str) -> str:
        return canonical_department(value)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    role: str
    status: str
    department: str


class AccountRequestOut(BaseModel):
    status: str
    message: str


class ApproveRequest(BaseModel):
    department: str | None = None

    @field_validator("department")
    @classmethod
    def known_department(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return canonical_department(value)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class AuditOut(BaseModel):
    id: str
    user_id: str | None
    action: str
    resource: str
    detail: str
    created_at: str
