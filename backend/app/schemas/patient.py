"""Patient Pydantic schemas with strict input sanitization."""

from datetime import date, datetime
import uuid

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.security import sanitize_text


ALLOWED_GENDERS = {"male", "female", "other", "prefer_not_to_say"}
ALLOWED_BLOOD_GROUPS = {"A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "Unknown"}


class PatientCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    date_of_birth: date
    gender: str = Field(min_length=2, max_length=30)
    phone: str = Field(min_length=7, max_length=30)
    email: EmailStr | None = None
    address: str | None = Field(default=None, max_length=500)
    blood_group: str | None = Field(default=None, max_length=10)
    emergency_contact_name: str | None = Field(default=None, max_length=150)
    emergency_contact_phone: str | None = Field(default=None, max_length=30)

    @field_validator("full_name", "phone", "address", "emergency_contact_name", "emergency_contact_phone")
    @classmethod
    def _clean_text(cls, v: str | None) -> str | None:
        return sanitize_text(v, allow_newlines=False)

    @field_validator("gender")
    @classmethod
    def _validate_gender(cls, v: str) -> str:
        cleaned = (sanitize_text(v, allow_newlines=False) or "").lower()
        if cleaned not in ALLOWED_GENDERS:
            raise ValueError(f"gender must be one of {sorted(ALLOWED_GENDERS)}")
        return cleaned

    @field_validator("blood_group")
    @classmethod
    def _validate_blood_group(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        cleaned = v.strip()
        if cleaned not in ALLOWED_BLOOD_GROUPS:
            raise ValueError(f"blood_group must be one of {sorted(ALLOWED_BLOOD_GROUPS)}")
        return cleaned

    @field_validator("date_of_birth")
    @classmethod
    def _validate_dob(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("date_of_birth cannot be in the future")
        if v.year < 1900:
            raise ValueError("date_of_birth must be after 1900")
        return v


class PatientUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    date_of_birth: date | None = None
    gender: str | None = None
    phone: str | None = Field(default=None, min_length=7, max_length=30)
    email: EmailStr | None = None
    address: str | None = Field(default=None, max_length=500)
    blood_group: str | None = None
    emergency_contact_name: str | None = Field(default=None, max_length=150)
    emergency_contact_phone: str | None = Field(default=None, max_length=30)

    @field_validator("full_name", "phone", "address", "emergency_contact_name", "emergency_contact_phone")
    @classmethod
    def _clean_text(cls, v: str | None) -> str | None:
        return sanitize_text(v, allow_newlines=False)


class PatientOut(BaseModel):
    id: uuid.UUID
    patient_uid: str
    full_name: str
    date_of_birth: date
    gender: str
    phone: str
    email: str | None = None
    address: str | None = None
    blood_group: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PatientListResponse(BaseModel):
    items: list[PatientOut]
    total: int
    page: int
    page_size: int
