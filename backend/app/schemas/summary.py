"""Structured AI medical summary and doctor approval schemas."""

from datetime import datetime
import uuid

from pydantic import BaseModel, Field, field_validator

from app.core.security import sanitize_text


class StructuredClinicalSummary(BaseModel):
    """Enforced 10-section non-diagnostic clinical summary schema."""

    patient_overview: str = Field(..., min_length=1)
    medical_history: str = Field(..., min_length=1)
    reported_symptoms: list[str] = Field(default_factory=list)
    existing_medical_conditions: list[str] = Field(default_factory=list)
    current_medications: list[str] = Field(default_factory=list)
    known_allergies: list[str] = Field(default_factory=list)
    important_laboratory_findings: list[str] = Field(default_factory=list)
    previous_treatments: list[str] = Field(default_factory=list)
    relevant_clinical_observations: list[str] = Field(default_factory=list)
    missing_or_uncertain_information: list[str] = Field(default_factory=list)
    extracted_facts_citations: list[str] = Field(default_factory=list)
    clinical_disclaimer: str = Field(
        default=(
            "AI-assisted synthesis of patient intake and uploaded documents. "
            "Not a medical diagnosis or treatment recommendation. Requires licensed physician verification."
        )
    )


class GenerateSummaryRequest(BaseModel):
    patient_id: uuid.UUID
    medical_record_id: uuid.UUID | None = None
    document_ids: list[uuid.UUID] = Field(default_factory=list)
    provider_override: str | None = Field(default=None, max_length=30)


class ApproveSummaryRequest(BaseModel):
    final_summary: StructuredClinicalSummary
    doctor_notes: str | None = Field(default=None, max_length=4000)

    @field_validator("doctor_notes")
    @classmethod
    def _clean_notes(cls, v: str | None) -> str | None:
        return sanitize_text(v, allow_newlines=True)


class ApprovedSummaryOut(BaseModel):
    id: uuid.UUID
    ai_summary_id: uuid.UUID
    doctor_id: uuid.UUID
    doctor_name: str | None = None
    doctor_registration_number: str | None = None
    final_summary: dict
    doctor_notes: str | None = None
    edits_made: bool
    export_count: int
    last_exported_at: datetime | None = None
    approved_at: datetime
    updated_at: datetime


class AISummaryOut(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    medical_record_id: uuid.UUID | None = None
    provider: str
    model_name: str
    prompt_version: str
    source_document_ids: list[str]
    structured_summary: dict
    uncertainty_flags: list[str]
    status: str
    created_at: datetime
    approved_summary: ApprovedSummaryOut | None = None
