"""User and Doctor management schemas."""

from datetime import datetime
import uuid

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.security import sanitize_text


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    role_name: str = Field(pattern="^(admin|doctor|kiosk_staff)$")
    registration_number: str | None = Field(default=None, max_length=80)
    specialization: str | None = Field(default=None, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=30)

    @field_validator("full_name", "registration_number", "specialization", "department", "phone")
    @classmethod
    def _clean(cls, v: str | None) -> str | None:
        return sanitize_text(v, allow_newlines=False)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    role_name: str | None = Field(default=None, pattern="^(admin|doctor|kiosk_staff)$")
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)
    specialization: str | None = Field(default=None, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    is_available: bool | None = None


class UserAdminOut(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    last_login_at: datetime | None = None
    created_at: datetime
    doctor_registration_number: str | None = None
    specialization: str | None = None
    department: str | None = None
    is_available: bool | None = None


class DoctorListItem(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    email: EmailStr
    registration_number: str
    specialization: str
    department: str
    is_available: bool
