"""Medical intake records endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_permission
from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.models.medical_record import MedicalRecord
from app.models.patient import Patient
from app.models.user import Doctor, User
from app.schemas.medical_record import (
    AssignedDoctorMini,
    MedicalRecordCreate,
    MedicalRecordOut,
    MedicalRecordUpdate,
)


router = APIRouter(prefix="/medical-records", tags=["Medical Records"])


def _serialize_record(rec: MedicalRecord) -> MedicalRecordOut:
    doc_mini = None
    if rec.assigned_doctor:
        doc_mini = AssignedDoctorMini(
            id=rec.assigned_doctor.id,
            registration_number=rec.assigned_doctor.registration_number,
            specialization=rec.assigned_doctor.specialization,
            department=rec.assigned_doctor.department,
            full_name=rec.assigned_doctor.user.full_name if rec.assigned_doctor.user else None,
        )
    return MedicalRecordOut(
        id=rec.id,
        patient_id=rec.patient_id,
        assigned_doctor_id=rec.assigned_doctor_id,
        visit_type=rec.visit_type,
        chief_complaint=rec.chief_complaint,
        reported_symptoms=rec.reported_symptoms or [],
        medical_history=rec.medical_history,
        existing_conditions=rec.existing_conditions or [],
        known_allergies=rec.known_allergies or [],
        current_medications=rec.current_medications or [],
        previous_treatments=rec.previous_treatments,
        vitals=rec.vitals or {},
        triage_priority=rec.triage_priority,
        status=rec.status,
        notes=rec.notes,
        assigned_doctor=doc_mini,
        created_at=rec.created_at,
        updated_at=rec.updated_at,
    )


@router.post("", response_model=MedicalRecordOut, status_code=status.HTTP_201_CREATED)
def create_medical_record(
    payload: MedicalRecordCreate,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.RECORD_CREATE)),
    db: Session = Depends(get_db),
) -> MedicalRecordOut:
    """Create a new intake medical record for a registered patient."""
    patient = db.execute(
        select(Patient).where(Patient.id == payload.patient_id, Patient.is_deleted.is_(False))
    ).scalar_one_or_none()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    if payload.assigned_doctor_id:
        doc = db.execute(
            select(Doctor).where(Doctor.id == payload.assigned_doctor_id)
        ).scalar_one_or_none()
        if not doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assigned doctor not found.")

    rec = MedicalRecord(
        patient_id=payload.patient_id,
        assigned_doctor_id=payload.assigned_doctor_id,
        created_by=current_user.id,
        visit_type=payload.visit_type,
        chief_complaint=payload.chief_complaint,
        reported_symptoms=payload.reported_symptoms,
        medical_history=payload.medical_history,
        existing_conditions=payload.existing_conditions,
        known_allergies=payload.known_allergies,
        current_medications=payload.current_medications,
        previous_treatments=payload.previous_treatments,
        vitals=payload.vitals.model_dump(exclude_none=True),
        triage_priority=payload.triage_priority,
        status="intake_submitted",
        notes=payload.notes,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    record_audit_log(
        db,
        action="medical_record.create",
        resource_type="medical_record",
        resource_id=rec.id,
        actor=current_user,
        request=request,
        details={"patient_id": str(rec.patient_id), "triage_priority": rec.triage_priority},
    )
    return _serialize_record(rec)


@router.get("", response_model=list[MedicalRecordOut])
def list_medical_records(
    patient_id: uuid.UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    triage_priority: str | None = Query(default=None),
    _current_user: User = Depends(require_permission(PermissionCode.RECORD_READ)),
    db: Session = Depends(get_db),
) -> list[MedicalRecordOut]:
    """List intake medical records with optional patient, status, and triage filters."""
    stmt = (
        select(MedicalRecord)
        .options(joinedload(MedicalRecord.assigned_doctor).joinedload(Doctor.user))
        .order_by(MedicalRecord.created_at.desc())
    )
    if patient_id:
        stmt = stmt.where(MedicalRecord.patient_id == patient_id)
    if status_filter:
        stmt = stmt.where(MedicalRecord.status == status_filter.strip().lower())
    if triage_priority:
        stmt = stmt.where(MedicalRecord.triage_priority == triage_priority.strip().lower())

    rows = db.execute(stmt).scalars().all()
    return [_serialize_record(r) for r in rows]


@router.get("/{record_id}", response_model=MedicalRecordOut)
def get_medical_record(
    record_id: uuid.UUID,
    _current_user: User = Depends(require_permission(PermissionCode.RECORD_READ)),
    db: Session = Depends(get_db),
) -> MedicalRecordOut:
    """Get a single medical record by UUID."""
    rec = db.execute(
        select(MedicalRecord)
        .options(joinedload(MedicalRecord.assigned_doctor).joinedload(Doctor.user))
        .where(MedicalRecord.id == record_id)
    ).scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medical record not found.")
    return _serialize_record(rec)


@router.patch("/{record_id}", response_model=MedicalRecordOut)
def update_medical_record(
    record_id: uuid.UUID,
    payload: MedicalRecordUpdate,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.RECORD_UPDATE)),
    db: Session = Depends(get_db),
) -> MedicalRecordOut:
    """Update doctor assignment, triage priority, or clinical status."""
    rec = db.execute(
        select(MedicalRecord).where(MedicalRecord.id == record_id)
    ).scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Medical record not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "assigned_doctor_id" in updates and updates["assigned_doctor_id"] is not None:
        doc = db.execute(
            select(Doctor).where(Doctor.id == updates["assigned_doctor_id"])
        ).scalar_one_or_none()
        if not doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found.")

    for k, v in updates.items():
        setattr(rec, k, v)
    db.commit()
    db.refresh(rec)

    record_audit_log(
        db,
        action="medical_record.update",
        resource_type="medical_record",
        resource_id=rec.id,
        actor=current_user,
        request=request,
        details={"updated_fields": sorted(updates.keys())},
    )
    return _serialize_record(rec)
