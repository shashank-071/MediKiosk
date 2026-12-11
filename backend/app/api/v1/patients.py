"""Patient registration, unique ID generation, search, and retrieval endpoints."""

from datetime import datetime, timezone
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.models.patient import Patient
from app.models.user import User
from app.schemas.patient import PatientCreate, PatientListResponse, PatientOut, PatientUpdate


router = APIRouter(prefix="/patients", tags=["Patients"])


def _generate_patient_uid(db: Session) -> str:
    """Generate a collision-free unique patient identifier (MK-YYYY-XXXXXX)."""
    year = datetime.now(timezone.utc).year
    for _ in range(10):
        suffix = f"{secrets.randbelow(900000) + 100000}"
        candidate = f"MK-{year}-{suffix}"
        exists = db.execute(
            select(Patient.id).where(Patient.patient_uid == candidate)
        ).scalar_one_or_none()
        if not exists:
            return candidate
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Unable to generate unique patient ID.",
    )


@router.post("", response_model=PatientOut, status_code=status.HTTP_201_CREATED)
def register_patient(
    payload: PatientCreate,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.PATIENT_CREATE)),
    db: Session = Depends(get_db),
) -> PatientOut:
    """Register a new patient and assign a unique hospital patient UID."""
    patient = Patient(
        patient_uid=_generate_patient_uid(db),
        full_name=payload.full_name,
        date_of_birth=payload.date_of_birth,
        gender=payload.gender,
        phone=payload.phone,
        email=str(payload.email) if payload.email else None,
        address=payload.address,
        blood_group=payload.blood_group,
        emergency_contact_name=payload.emergency_contact_name,
        emergency_contact_phone=payload.emergency_contact_phone,
        created_by=current_user.id,
    )
    db.add(patient)
    db.commit()
    db.refresh(patient)

    record_audit_log(
        db,
        action="patient.create",
        resource_type="patient",
        resource_id=patient.id,
        actor=current_user,
        request=request,
        details={"patient_uid": patient.patient_uid},
    )
    return PatientOut.model_validate(patient)


@router.get("", response_model=PatientListResponse)
def list_patients(
    q: str | None = Query(default=None, max_length=120, description="Search by UID, name, or phone"),
    gender: str | None = Query(default=None, max_length=30),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _current_user: User = Depends(require_permission(PermissionCode.PATIENT_READ)),
    db: Session = Depends(get_db),
) -> PatientListResponse:
    """Search and paginate active registered patients."""
    stmt = select(Patient).where(Patient.is_deleted.is_(False))
    count_stmt = select(func.count(Patient.id)).where(Patient.is_deleted.is_(False))

    if q and q.strip():
        term = f"%{q.strip()}%"
        search_filter = or_(
            Patient.patient_uid.ilike(term),
            Patient.full_name.ilike(term),
            Patient.phone.ilike(term),
        )
        stmt = stmt.where(search_filter)
        count_stmt = count_stmt.where(search_filter)

    if gender and gender.strip():
        stmt = stmt.where(Patient.gender == gender.strip().lower())
        count_stmt = count_stmt.where(Patient.gender == gender.strip().lower())

    total = db.execute(count_stmt).scalar_one()
    rows = (
        db.execute(
            stmt.order_by(Patient.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )

    return PatientListResponse(
        items=[PatientOut.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{patient_id}", response_model=PatientOut)
def get_patient(
    patient_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.PATIENT_READ)),
    db: Session = Depends(get_db),
) -> PatientOut:
    """Retrieve a single patient record by UUID."""
    patient = db.execute(
        select(Patient).where(Patient.id == patient_id, Patient.is_deleted.is_(False))
    ).scalar_one_or_none()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    record_audit_log(
        db,
        action="patient.read",
        resource_type="patient",
        resource_id=patient.id,
        actor=current_user,
        request=request,
        details={"patient_uid": patient.patient_uid},
    )
    return PatientOut.model_validate(patient)


@router.put("/{patient_id}", response_model=PatientOut)
def update_patient(
    patient_id: uuid.UUID,
    payload: PatientUpdate,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.PATIENT_UPDATE)),
    db: Session = Depends(get_db),
) -> PatientOut:
    """Update patient demographics."""
    patient = db.execute(
        select(Patient).where(Patient.id == patient_id, Patient.is_deleted.is_(False))
    ).scalar_one_or_none()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if field == "email" and value is not None:
            value = str(value)
        setattr(patient, field, value)

    db.commit()
    db.refresh(patient)

    record_audit_log(
        db,
        action="patient.update",
        resource_type="patient",
        resource_id=patient.id,
        actor=current_user,
        request=request,
        details={"updated_fields": sorted(updates.keys())},
    )
    return PatientOut.model_validate(patient)


@router.delete("/{patient_id}", status_code=status.HTTP_200_OK)
def delete_patient(
    patient_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.PATIENT_DELETE)),
    db: Session = Depends(get_db),
) -> dict:
    """Soft-delete a patient record while preserving audit traceability."""
    patient = db.execute(
        select(Patient).where(Patient.id == patient_id, Patient.is_deleted.is_(False))
    ).scalar_one_or_none()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    patient.is_deleted = True
    patient.deleted_at = datetime.now(timezone.utc)
    db.commit()

    record_audit_log(
        db,
        action="patient.soft_delete",
        resource_type="patient",
        resource_id=patient.id,
        actor=current_user,
        request=request,
        details={"patient_uid": patient.patient_uid},
    )
    return {"message": f"Patient {patient.patient_uid} deactivated."}
