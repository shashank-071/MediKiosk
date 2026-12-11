"""MedicalRecord (intake) Pydantic schemas."""

from datetime import datetime
import uuid

from pydantic import BaseModel, Field, field_validator

from app.core.security import sanitize_text


ALLOWED_VISIT_TYPES = {"outpatient", "emergency", "follow_up", "teleconsult", "diagnostic"}
ALLOWED_TRIAGE = {"routine", "urgent", "emergency"}
ALLOWED_RECORD_STATUS = {"intake_submitted", "under_review", "summarized", "approved", "completed"}


class VitalsPayload(BaseModel):
    temperature_c: float | None = Field(default=None, ge=30.0, le=45.0)
    blood_pressure: str | None = Field(default=None, max_length=20)
    heart_rate_bpm: int | None = Field(default=None, ge=20, le=260)
    spo2_percent: int | None = Field(default=None, ge=40, le=100)
    respiratory_rate: int | None = Field(default=None, ge=5, le=80)
    weight_kg: float | None = Field(default=None, ge=0.5, le=400.0)
    height_cm: float | None = Field(default=None, ge=20.0, le=270.0)


class MedicalRecordCreate(BaseModel):
    patient_id: uuid.UUID
    assigned_doctor_id: uuid.UUID | None = None
    visit_type: str = Field(default="outpatient")
    chief_complaint: str = Field(min_length=3, max_length=2000)
    reported_symptoms: list[str] = Field(default_factory=list, max_length=40)
    medical_history: str | None = Field(default=None, max_length=4000)
    existing_conditions: list[str] = Field(default_factory=list, max_length=40)
    known_allergies: list[str] = Field(default_factory=list, max_length=40)
    current_medications: list[str] = Field(default_factory=list, max_length=50)
    previous_treatments: str | None = Field(default=None, max_length=3000)
    vitals: VitalsPayload = Field(default_factory=VitalsPayload)
    triage_priority: str = Field(default="routine")
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("chief_complaint", "medical_history", "previous_treatments", "notes")
    @classmethod
    def _clean_text(cls, v: str | None) -> str | None:
        return sanitize_text(v, allow_newlines=True)

    @field_validator("reported_symptoms", "existing_conditions", "known_allergies", "current_medications")
    @classmethod
    def _clean_list(cls, items: list[str]) -> list[str]:
        result: list[str] = []
        for item in items:
            cleaned = sanitize_text(item, allow_newlines=False)
            if cleaned:
                result.append(cleaned[:160])
        return result

    @field_validator("visit_type")
    @classmethod
    def _validate_visit(cls, v: str) -> str:
        val = v.strip().lower()
        if val not in ALLOWED_VISIT_TYPES:
            raise ValueError(f"visit_type must be one of {sorted(ALLOWED_VISIT_TYPES)}")
        return val

    @field_validator("triage_priority")
    @classmethod
    def _validate_triage(cls, v: str) -> str:
        val = v.strip().lower()
        if val not in ALLOWED_TRIAGE:
            raise ValueError(f"triage_priority must be one of {sorted(ALLOWED_TRIAGE)}")
        return val


class MedicalRecordUpdate(BaseModel):
    assigned_doctor_id: uuid.UUID | None = None
    triage_priority: str | None = None
    status: str | None = None
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("status")
    @classmethod
    def _validate_status(cls, v: str | None) -> str | None:
        if v is None:
            return None
        val = v.strip().lower()
        if val not in ALLOWED_RECORD_STATUS:
            raise ValueError(f"status must be one of {sorted(ALLOWED_RECORD_STATUS)}")
        return val


class AssignedDoctorMini(BaseModel):
    id: uuid.UUID
    registration_number: str
    specialization: str
    department: str
    full_name: str | None = None


class MedicalRecordOut(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    assigned_doctor_id: uuid.UUID | None = None
    visit_type: str
    chief_complaint: str
    reported_symptoms: list[str]
    medical_history: str | None = None
    existing_conditions: list[str]
    known_allergies: list[str]
    current_medications: list[str]
    previous_treatments: str | None = None
    vitals: dict
    triage_priority: str
    status: str
    notes: str | None = None
    assigned_doctor: AssignedDoctorMini | None = None
    created_at: datetime
    updated_at: datetime
