"""AI medical summary generation, doctor approval, and PDF export endpoints."""

from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_permission
from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.models.document import UploadedDocument
from app.models.medical_record import MedicalRecord
from app.models.patient import Patient
from app.models.summary import AISummary, ApprovedSummary
from app.models.user import Doctor, User
from app.schemas.summary import (
    AISummaryOut,
    ApproveSummaryRequest,
    ApprovedSummaryOut,
    GenerateSummaryRequest,
)
from app.services.ai_service import (
    AIServiceError,
    AIServiceUnavailableError,
    generate_clinical_summary,
)
from app.services.pdf_service import generate_summary_pdf


router = APIRouter(prefix="/summaries", tags=["AI Summaries & Approval"])


def _serialize_summary(s: AISummary) -> AISummaryOut:
    approved_out = None
    if s.approved_summary:
        app_row = s.approved_summary
        doc = app_row.doctor
        approved_out = ApprovedSummaryOut(
            id=app_row.id,
            ai_summary_id=app_row.ai_summary_id,
            doctor_id=app_row.doctor_id,
            doctor_name=doc.user.full_name if doc and doc.user else None,
            doctor_registration_number=doc.registration_number if doc else None,
            final_summary=app_row.final_summary,
            doctor_notes=app_row.doctor_notes,
            edits_made=app_row.edits_made,
            export_count=app_row.export_count,
            last_exported_at=app_row.last_exported_at,
            approved_at=app_row.approved_at,
            updated_at=app_row.updated_at,
        )
    return AISummaryOut(
        id=s.id,
        patient_id=s.patient_id,
        medical_record_id=s.medical_record_id,
        provider=s.provider,
        model_name=s.model_name,
        prompt_version=s.prompt_version,
        source_document_ids=s.source_document_ids or [],
        structured_summary=s.structured_summary,
        uncertainty_flags=s.uncertainty_flags or [],
        status=s.status,
        created_at=s.created_at,
        approved_summary=approved_out,
    )


@router.post("/generate", response_model=AISummaryOut, status_code=status.HTTP_201_CREATED)
def generate_summary(
    payload: GenerateSummaryRequest,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.SUMMARY_GENERATE)),
    db: Session = Depends(get_db),
) -> AISummaryOut:
    """Generate a structured, non-diagnostic AI summary from intake & OCR sources."""
    patient = db.execute(
        select(Patient).where(Patient.id == payload.patient_id, Patient.is_deleted.is_(False))
    ).scalar_one_or_none()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    record: MedicalRecord | None = None
    if payload.medical_record_id:
        record = db.execute(
            select(MedicalRecord).where(
                MedicalRecord.id == payload.medical_record_id,
                MedicalRecord.patient_id == patient.id,
            )
        ).scalar_one_or_none()
        if not record:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medical record not found.")
    else:
        record = db.execute(
            select(MedicalRecord)
            .where(MedicalRecord.patient_id == patient.id)
            .order_by(MedicalRecord.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()

    doc_stmt = (
        select(UploadedDocument)
        .options(joinedload(UploadedDocument.ocr_result))
        .where(UploadedDocument.patient_id == patient.id, UploadedDocument.is_deleted.is_(False))
        .order_by(UploadedDocument.created_at.desc())
    )
    if payload.document_ids:
        doc_stmt = doc_stmt.where(UploadedDocument.id.in_(payload.document_ids))

    docs = db.execute(doc_stmt).scalars().all()
    if not record and not docs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Patient must have at least one intake medical record or uploaded document to summarize.",
        )

    documents_payload = []
    used_doc_ids: list[str] = []
    for d in docs:
        if d.ocr_result:
            text_to_use = d.ocr_result.verified_text or d.ocr_result.raw_text
            if text_to_use.strip():
                used_doc_ids.append(str(d.id))
                documents_payload.append(
                    {
                        "id": str(d.id),
                        "original_filename": d.original_filename,
                        "document_type": d.document_type,
                        "is_verified": d.ocr_result.is_verified,
                        "confidence_score": d.ocr_result.confidence_score,
                        "text": text_to_use,
                    }
                )

    patient_dict = {
        "patient_uid": patient.patient_uid,
        "full_name": patient.full_name,
        "date_of_birth": str(patient.date_of_birth),
        "gender": patient.gender,
        "blood_group": patient.blood_group,
    }
    record_dict = None
    if record:
        record_dict = {
            "visit_type": record.visit_type,
            "triage_priority": record.triage_priority,
            "chief_complaint": record.chief_complaint,
            "reported_symptoms": record.reported_symptoms,
            "medical_history": record.medical_history,
            "existing_conditions": record.existing_conditions,
            "known_allergies": record.known_allergies,
            "current_medications": record.current_medications,
            "previous_treatments": record.previous_treatments,
            "vitals": record.vitals,
            "notes": record.notes,
        }

    try:
        result = generate_clinical_summary(
            patient_dict=patient_dict,
            record_dict=record_dict,
            documents_payload=documents_payload,
            provider_override=payload.provider_override,
        )
    except AIServiceUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except AIServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    summary = AISummary(
        patient_id=patient.id,
        medical_record_id=record.id if record else None,
        generated_by=current_user.id,
        provider=result.provider,
        model_name=result.model_name,
        prompt_version=result.prompt_version,
        source_document_ids=used_doc_ids,
        structured_summary=result.structured_summary,
        uncertainty_flags=result.uncertainty_flags,
        status="pending_review",
    )
    db.add(summary)
    if record and record.status in {"intake_submitted", "under_review"}:
        record.status = "summarized"
    db.commit()
    db.refresh(summary)

    record_audit_log(
        db,
        action="summary.generate",
        resource_type="ai_summary",
        resource_id=summary.id,
        actor=current_user,
        request=request,
        details={"patient_id": str(patient.id), "provider": result.provider, "model": result.model_name},
    )
    return _serialize_summary(summary)


@router.get("", response_model=list[AISummaryOut])
def list_summaries(
    patient_id: uuid.UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    _current_user: User = Depends(require_permission(PermissionCode.SUMMARY_READ)),
    db: Session = Depends(get_db),
) -> list[AISummaryOut]:
    """List AI summaries (with optional patient or status filter)."""
    stmt = (
        select(AISummary)
        .options(
            joinedload(AISummary.approved_summary).joinedload(ApprovedSummary.doctor).joinedload(Doctor.user)
        )
        .order_by(AISummary.created_at.desc())
    )
    if patient_id:
        stmt = stmt.where(AISummary.patient_id == patient_id)
    if status_filter:
        stmt = stmt.where(AISummary.status == status_filter.strip().lower())

    rows = db.execute(stmt).unique().scalars().all()
    return [_serialize_summary(r) for r in rows]


@router.get("/{summary_id}", response_model=AISummaryOut)
def get_summary(
    summary_id: uuid.UUID,
    _current_user: User = Depends(require_permission(PermissionCode.SUMMARY_READ)),
    db: Session = Depends(get_db),
) -> AISummaryOut:
    """Retrieve a single AI summary and its doctor approval record if finalized."""
    summary = db.execute(
        select(AISummary)
        .options(
            joinedload(AISummary.approved_summary).joinedload(ApprovedSummary.doctor).joinedload(Doctor.user)
        )
        .where(AISummary.id == summary_id)
    ).unique().scalar_one_or_none()
    if not summary:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI summary not found.")
    return _serialize_summary(summary)


@router.post("/{summary_id}/approve", response_model=AISummaryOut)
def approve_summary(
    summary_id: uuid.UUID,
    payload: ApproveSummaryRequest,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.SUMMARY_APPROVE)),
    db: Session = Depends(get_db),
) -> AISummaryOut:
    """Allow an attending doctor to edit, verify, and approve an AI summary."""
    doctor = db.execute(select(Doctor).where(Doctor.user_id == current_user.id)).scalar_one_or_none()
    if not doctor:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only users with a registered Doctor profile can approve clinical summaries.",
        )

    summary = db.execute(
        select(AISummary)
        .options(joinedload(AISummary.approved_summary))
        .where(AISummary.id == summary_id)
    ).unique().scalar_one_or_none()
    if not summary:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI summary not found.")

    final_dict = payload.final_summary.model_dump()
    edits_made = final_dict != summary.structured_summary

    if summary.approved_summary:
        approved = summary.approved_summary
        approved.final_summary = final_dict
        approved.doctor_notes = payload.doctor_notes
        approved.edits_made = edits_made
        approved.doctor_id = doctor.id
    else:
        approved = ApprovedSummary(
            ai_summary_id=summary.id,
            doctor_id=doctor.id,
            final_summary=final_dict,
            doctor_notes=payload.doctor_notes,
            edits_made=edits_made,
        )
        db.add(approved)

    summary.status = "approved"
    if summary.medical_record_id:
        rec = db.execute(
            select(MedicalRecord).where(MedicalRecord.id == summary.medical_record_id)
        ).scalar_one_or_none()
        if rec:
            rec.status = "approved"

    db.commit()
    db.refresh(summary)

    record_audit_log(
        db,
        action="summary.approve",
        resource_type="approved_summary",
        resource_id=approved.id,
        actor=current_user,
        request=request,
        details={"ai_summary_id": str(summary.id), "edits_made": edits_made},
    )
    return get_summary(summary_id, current_user, db)


@router.get("/{summary_id}/export-pdf")
def export_summary_pdf(
    summary_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.SUMMARY_EXPORT)),
    db: Session = Depends(get_db),
) -> Response:
    """Export a doctor-approved clinical summary as a formatted PDF document."""
    summary = db.execute(
        select(AISummary)
        .options(
            joinedload(AISummary.patient),
            joinedload(AISummary.approved_summary).joinedload(ApprovedSummary.doctor).joinedload(Doctor.user),
        )
        .where(AISummary.id == summary_id)
    ).unique().scalar_one_or_none()
    if not summary:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI summary not found.")
    if not summary.approved_summary or summary.status != "approved":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Summary must be reviewed and approved by a doctor before PDF export.",
        )

    approved = summary.approved_summary
    patient = summary.patient
    doc = approved.doctor
    pdf_bytes = generate_summary_pdf(
        patient={
            "patient_uid": patient.patient_uid,
            "full_name": patient.full_name,
            "date_of_birth": str(patient.date_of_birth),
            "gender": patient.gender,
            "blood_group": patient.blood_group,
            "phone": patient.phone,
        },
        summary=approved.final_summary,
        doctor={
            "full_name": doc.user.full_name if doc and doc.user else "Attending Physician",
            "registration_number": doc.registration_number if doc else "N/A",
            "department": doc.department if doc else "General Medicine",
        },
        approved_at=approved.approved_at,
        doctor_notes=approved.doctor_notes,
    )

    approved.export_count += 1
    approved.last_exported_at = datetime.now(timezone.utc)
    db.commit()

    record_audit_log(
        db,
        action="summary.export_pdf",
        resource_type="approved_summary",
        resource_id=approved.id,
        actor=current_user,
        request=request,
        details={"patient_uid": patient.patient_uid},
    )

    filename = f"MediKiosk_{patient.patient_uid}_Summary.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
