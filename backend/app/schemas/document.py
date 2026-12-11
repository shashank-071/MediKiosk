"""UploadedDocument and OCRResult Pydantic schemas."""

from datetime import datetime
import uuid

from pydantic import BaseModel, Field, field_validator

from app.core.security import sanitize_text


ALLOWED_DOCUMENT_TYPES = {"prescription", "lab_report", "discharge_summary", "imaging_report", "other"}


class OCRResultOut(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    engine_used: str
    raw_text: str
    verified_text: str | None = None
    confidence_score: float | None = None
    page_count: int
    preprocessing_notes: str | None = None
    is_verified: bool
    verified_by: uuid.UUID | None = None
    verified_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OCRVerifyRequest(BaseModel):
    verified_text: str = Field(min_length=1, max_length=200000)

    @field_validator("verified_text")
    @classmethod
    def _clean(cls, v: str) -> str:
        return sanitize_text(v, allow_newlines=True) or ""


class DocumentOut(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    medical_record_id: uuid.UUID | None = None
    original_filename: str
    mime_type: str
    file_size_bytes: int
    sha256_hash: str
    document_type: str
    processing_status: str
    processing_error: str | None = None
    created_at: datetime
    ocr_result: OCRResultOut | None = None

    model_config = {"from_attributes": True}
