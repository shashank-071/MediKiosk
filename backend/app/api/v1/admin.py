"""Administration endpoints: users, doctors, roles/permissions, stats, document monitor, and audit logs."""

from datetime import datetime, timedelta, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_permission
from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.core.security import hash_password
from app.models.audit_log import AuditLog
from app.models.document import UploadedDocument
from app.models.medical_record import MedicalRecord
from app.models.patient import Patient
from app.models.summary import AISummary, ApprovedSummary
from app.models.user import Doctor, Permission, Role, RolePermission, User
from app.schemas.admin import (
    AdminStatsOut,
    AuditLogListResponse,
    AuditLogOut,
    PermissionOut,
    RoleOut,
    RolePermissionUpdate,
)
from app.schemas.user import DoctorListItem, UserAdminOut, UserCreate, UserUpdate


router = APIRouter(prefix="/admin", tags=["Administration & Governance"])


def _serialize_admin_user(u: User) -> UserAdminOut:
    doc = u.doctor_profile
    return UserAdminOut(
        id=u.id,
        email=u.email,
        full_name=u.full_name,
        role=u.role.name if u.role else "unknown",
        is_active=u.is_active,
        last_login_at=u.last_login_at,
        created_at=u.created_at,
        doctor_registration_number=doc.registration_number if doc else None,
        specialization=doc.specialization if doc else None,
        department=doc.department if doc else None,
        is_available=doc.is_available if doc else None,
    )


@router.get("/doctors", response_model=list[DoctorListItem])
def list_doctors(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DoctorListItem]:
    """List active doctors for intake assignment and doctor directory views."""
    docs = (
        db.execute(
            select(Doctor)
            .options(joinedload(Doctor.user))
            .join(User, Doctor.user_id == User.id)
            .where(User.is_active.is_(True))
            .order_by(User.full_name.asc())
        )
        .scalars()
        .all()
    )
    return [
        DoctorListItem(
            id=d.id,
            user_id=d.user_id,
            full_name=d.user.full_name,
            email=d.user.email,
            registration_number=d.registration_number,
            specialization=d.specialization,
            department=d.department,
            is_available=d.is_available,
        )
        for d in docs
    ]


@router.get("/stats", response_model=AdminStatsOut)
def get_admin_stats(
    _current_user: User = Depends(require_permission(PermissionCode.ADMIN_STATS_VIEW)),
    db: Session = Depends(get_db),
) -> AdminStatsOut:
    """Return real-time operational statistics for the admin dashboard."""
    seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)

    return AdminStatsOut(
        total_patients=db.execute(
            select(func.count(Patient.id)).where(Patient.is_deleted.is_(False))
        ).scalar_one(),
        total_medical_records=db.execute(select(func.count(MedicalRecord.id))).scalar_one(),
        pending_review_records=db.execute(
            select(func.count(MedicalRecord.id)).where(
                MedicalRecord.status.in_(["intake_submitted", "under_review", "summarized"])
            )
        ).scalar_one(),
        total_documents=db.execute(
            select(func.count(UploadedDocument.id)).where(UploadedDocument.is_deleted.is_(False))
        ).scalar_one(),
        documents_ocr_completed=db.execute(
            select(func.count(UploadedDocument.id)).where(
                UploadedDocument.is_deleted.is_(False),
                UploadedDocument.processing_status.in_(["ocr_completed", "ocr_verified"]),
            )
        ).scalar_one(),
        documents_ocr_verified=db.execute(
            select(func.count(UploadedDocument.id)).where(
                UploadedDocument.is_deleted.is_(False),
                UploadedDocument.processing_status == "ocr_verified",
            )
        ).scalar_one(),
        documents_failed=db.execute(
            select(func.count(UploadedDocument.id)).where(
                UploadedDocument.is_deleted.is_(False),
                UploadedDocument.processing_status == "ocr_failed",
            )
        ).scalar_one(),
        total_ai_summaries=db.execute(select(func.count(AISummary.id))).scalar_one(),
        approved_summaries=db.execute(select(func.count(ApprovedSummary.id))).scalar_one(),
        total_users=db.execute(select(func.count(User.id))).scalar_one(),
        active_doctors=db.execute(
            select(func.count(Doctor.id))
            .join(User, Doctor.user_id == User.id)
            .where(User.is_active.is_(True), Doctor.is_available.is_(True))
        ).scalar_one(),
        recent_registrations_7d=db.execute(
            select(func.count(Patient.id)).where(
                Patient.is_deleted.is_(False),
                Patient.created_at >= seven_days_ago,
            )
        ).scalar_one(),
    )


@router.get("/users", response_model=list[UserAdminOut])
def list_users(
    _current_user: User = Depends(require_permission(PermissionCode.ADMIN_USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> list[UserAdminOut]:
    """List all staff, doctor, and admin user accounts."""
    users = (
        db.execute(
            select(User)
            .options(joinedload(User.role), joinedload(User.doctor_profile))
            .order_by(User.created_at.desc())
        )
        .unique()
        .scalars()
        .all()
    )
    return [_serialize_admin_user(u) for u in users]


@router.post("/users", response_model=UserAdminOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.ADMIN_USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> UserAdminOut:
    """Create a new staff, doctor, or administrator account."""
    email = payload.email.lower().strip()
    if db.execute(select(User.id).where(User.email == email)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already exists.")

    role = db.execute(select(Role).where(Role.name == payload.role_name)).scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found.")

    if payload.role_name == "doctor":
        if not payload.registration_number or not payload.specialization or not payload.department:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Doctors require registration_number, specialization, and department.",
            )
        reg_exists = db.execute(
            select(Doctor.id).where(Doctor.registration_number == payload.registration_number)
        ).scalar_one_or_none()
        if reg_exists:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Doctor registration number already exists.",
            )

    user = User(
        email=email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role_id=role.id,
        is_active=True,
    )
    db.add(user)
    db.flush()

    if payload.role_name == "doctor":
        doctor = Doctor(
            user_id=user.id,
            registration_number=payload.registration_number,  # type: ignore[arg-type]
            specialization=payload.specialization,  # type: ignore[arg-type]
            department=payload.department,  # type: ignore[arg-type]
            phone=payload.phone,
            is_available=True,
        )
        db.add(doctor)

    db.commit()
    db.refresh(user)

    record_audit_log(
        db,
        action="admin.user_create",
        resource_type="user",
        resource_id=user.id,
        actor=current_user,
        request=request,
        details={"created_email": user.email, "role": role.name},
    )
    return _serialize_admin_user(user)


@router.patch("/users/{user_id}", response_model=UserAdminOut)
def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.ADMIN_USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> UserAdminOut:
    """Update user status, role, password, or doctor profile fields."""
    user = db.execute(
        select(User).options(joinedload(User.role), joinedload(User.doctor_profile)).where(User.id == user_id)
    ).unique().scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if user.id == current_user.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own active administrator account.",
        )

    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)
    if payload.role_name is not None:
        role = db.execute(select(Role).where(Role.name == payload.role_name)).scalar_one_or_none()
        if not role:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found.")
        user.role_id = role.id

    if user.doctor_profile:
        if payload.specialization is not None:
            user.doctor_profile.specialization = payload.specialization
        if payload.department is not None:
            user.doctor_profile.department = payload.department
        if payload.is_available is not None:
            user.doctor_profile.is_available = payload.is_available

    db.commit()
    db.refresh(user)

    record_audit_log(
        db,
        action="admin.user_update",
        resource_type="user",
        resource_id=user.id,
        actor=current_user,
        request=request,
        details={"updated_email": user.email},
    )
    return _serialize_admin_user(user)


@router.get("/roles", response_model=list[RoleOut])
def list_roles(
    _current_user: User = Depends(require_permission(PermissionCode.ADMIN_ROLES_MANAGE)),
    db: Session = Depends(get_db),
) -> list[RoleOut]:
    """List all roles and their assigned permissions."""
    roles = (
        db.execute(
            select(Role)
            .options(joinedload(Role.role_permissions).joinedload(RolePermission.permission))
            .order_by(Role.id.asc())
        )
        .unique()
        .scalars()
        .all()
    )
    return [
        RoleOut(
            id=r.id,
            name=r.name,
            description=r.description,
            permissions=sorted(rp.permission.code for rp in r.role_permissions if rp.permission),
        )
        for r in roles
    ]


@router.get("/permissions", response_model=list[PermissionOut])
def list_permissions(
    _current_user: User = Depends(require_permission(PermissionCode.ADMIN_ROLES_MANAGE)),
    db: Session = Depends(get_db),
) -> list[PermissionOut]:
    """List all available granular permissions."""
    perms = db.execute(select(Permission).order_by(Permission.code.asc())).scalars().all()
    return [PermissionOut(id=p.id, code=p.code, description=p.description) for p in perms]


@router.put("/roles/{role_id}/permissions", response_model=RoleOut)
def update_role_permissions(
    role_id: int,
    payload: RolePermissionUpdate,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.ADMIN_ROLES_MANAGE)),
    db: Session = Depends(get_db),
) -> RoleOut:
    """Update the set of permissions granted to a role."""
    role = db.execute(
        select(Role).options(joinedload(Role.role_permissions)).where(Role.id == role_id)
    ).unique().scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found.")

    perms = db.execute(
        select(Permission).where(Permission.code.in_(payload.permission_codes))
    ).scalars().all()
    found_codes = {p.code for p in perms}
    missing = set(payload.permission_codes) - found_codes
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown permission codes: {sorted(missing)}",
        )

    role.role_permissions.clear()
    db.flush()
    for p in perms:
        role.role_permissions.append(RolePermission(role_id=role.id, permission_id=p.id))
    db.commit()

    record_audit_log(
        db,
        action="admin.role_permissions_update",
        resource_type="role",
        resource_id=str(role.id),
        actor=current_user,
        request=request,
        details={"role": role.name, "permissions": sorted(found_codes)},
    )
    return RoleOut(
        id=role.id,
        name=role.name,
        description=role.description,
        permissions=sorted(found_codes),
    )


@router.get("/audit-logs", response_model=AuditLogListResponse)
def list_audit_logs(
    action: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _current_user: User = Depends(require_permission(PermissionCode.ADMIN_AUDIT_VIEW)),
    db: Session = Depends(get_db),
) -> AuditLogListResponse:
    """Browse immutable security and clinical audit logs."""
    stmt = select(AuditLog)
    count_stmt = select(func.count(AuditLog.id))
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action.strip()}%"))
        count_stmt = count_stmt.where(AuditLog.action.ilike(f"%{action.strip()}%"))
    if resource_type:
        stmt = stmt.where(AuditLog.resource_type == resource_type.strip())
        count_stmt = count_stmt.where(AuditLog.resource_type == resource_type.strip())

    total = db.execute(count_stmt).scalar_one()
    rows = (
        db.execute(
            stmt.order_by(AuditLog.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )
    return AuditLogListResponse(
        items=[AuditLogOut.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )
