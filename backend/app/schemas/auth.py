"""Login and user payloads."""

from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=200)
    department: str = Field(default="General", min_length=1, max_length=128)
    role: Literal["admin", "analyst", "employee"] | None = None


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
