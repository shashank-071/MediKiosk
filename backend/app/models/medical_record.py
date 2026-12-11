"""MedicalRecord (patient intake visit) ORM model."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import DateTime, ForeignKey, JSON, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class MedicalRecord(Base):
    __tablename__ = "medical_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assigned_doctor_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    visit_type: Mapped[str] = mapped_column(String(40), nullable=False, default="outpatient")
    chief_complaint: Mapped[str] = mapped_column(Text, nullable=False)
    reported_symptoms: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    medical_history: Mapped[str | None] = mapped_column(Text, nullable=True)
    existing_conditions: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    known_allergies: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    current_medications: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    previous_treatments: Mapped[str | None] = mapped_column(Text, nullable=True)
    vitals: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    triage_priority: Mapped[str] = mapped_column(String(20), nullable=False, default="routine")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="intake_submitted", index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    patient: Mapped["Patient"] = relationship(back_populates="medical_records")
    assigned_doctor: Mapped["Doctor | None"] = relationship(lazy="joined")
    documents: Mapped[list["UploadedDocument"]] = relationship(back_populates="medical_record")
    ai_summaries: Mapped[list["AISummary"]] = relationship(back_populates="medical_record")
