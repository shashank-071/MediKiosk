"""Authentication and token Pydantic schemas."""

import uuid
from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=20)


class DoctorProfileOut(BaseModel):
    id: uuid.UUID
    registration_number: str
    specialization: str
    department: str
    phone: str | None = None
    is_available: bool

    model_config = {"from_attributes": True}


class UserOut(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    permissions: list[str]
    is_active: bool
    doctor_profile: DoctorProfileOut | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserOut
