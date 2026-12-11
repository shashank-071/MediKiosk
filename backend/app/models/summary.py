"""AISummary and ApprovedSummary ORM models."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AISummary(Base):
    __tablename__ = "ai_summaries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    medical_record_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medical_records.id", ondelete="SET NULL"), nullable=True, index=True
    )
    generated_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(30), nullable=False, default="v1.0")
    source_document_ids: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    structured_summary: Mapped[dict] = mapped_column(JSONType, nullable=False)
    uncertainty_flags: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending_review", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    patient: Mapped["Patient"] = relationship(back_populates="ai_summaries")
    medical_record: Mapped["MedicalRecord | None"] = relationship(back_populates="ai_summaries")
    approved_summary: Mapped["ApprovedSummary | None"] = relationship(
        back_populates="ai_summary", uselist=False, cascade="all, delete-orphan"
    )


class ApprovedSummary(Base):
    __tablename__ = "approved_summaries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ai_summary_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_summaries.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("doctors.id", ondelete="RESTRICT"), nullable=False, index=True
    )

    final_summary: Mapped[dict] = mapped_column(JSONType, nullable=False)
    doctor_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    edits_made: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    export_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_exported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    ai_summary: Mapped["AISummary"] = relationship(back_populates="approved_summary")
    doctor: Mapped["Doctor"] = relationship(lazy="joined")
