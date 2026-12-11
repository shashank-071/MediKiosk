"""Authentication endpoints (login, refresh, current user profile, logout)."""

from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.audit import record_audit_log
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.models.user import Role, RolePermission, User
from app.schemas.auth import DoctorProfileOut, LoginRequest, RefreshRequest, TokenResponse, UserOut


router = APIRouter(prefix="/auth", tags=["Authentication"])


def _serialize_user(user: User) -> UserOut:
    doc = None
    if user.doctor_profile:
        doc = DoctorProfileOut.model_validate(user.doctor_profile)
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name if user.role else "unknown",
        permissions=sorted(user.permission_codes),
        is_active=user.is_active,
        doctor_profile=doc,
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate user credentials and issue JWT access + refresh tokens."""
    stmt = (
        select(User)
        .options(
            joinedload(User.role).joinedload(Role.role_permissions).joinedload(RolePermission.permission),
            joinedload(User.doctor_profile),
        )
        .where(User.email == payload.email.lower().strip())
    )
    user = db.execute(stmt).unique().scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        record_audit_log(
            db,
            action="auth.login_failed",
            resource_type="user",
            actor_email=payload.email.lower(),
            actor_role="anonymous",
            status="failure",
            request=request,
            details={"reason": "invalid_credentials"},
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        record_audit_log(
            db,
            action="auth.login_blocked",
            resource_type="user",
            resource_id=user.id,
            actor=user,
            status="failure",
            request=request,
            details={"reason": "account_inactive"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact your hospital administrator.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()

    role_name = user.role.name
    access_token = create_access_token(str(user.id), role_name)
    refresh_token = create_refresh_token(str(user.id), role_name)

    record_audit_log(
        db,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        actor=user,
        request=request,
    )
    settings = get_settings()
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=_serialize_user(user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Exchange a valid refresh token for a fresh access and refresh token pair."""
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
        user_id = uuid.UUID(str(decoded.get("sub")))
    except (jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        ) from exc

    stmt = (
        select(User)
        .options(
            joinedload(User.role).joinedload(Role.role_permissions).joinedload(RolePermission.permission),
            joinedload(User.doctor_profile),
        )
        .where(User.id == user_id)
    )
    user = db.execute(stmt).unique().scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or missing.",
        )

    settings = get_settings()
    role_name = user.role.name
    return TokenResponse(
        access_token=create_access_token(str(user.id), role_name),
        refresh_token=create_refresh_token(str(user.id), role_name),
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=_serialize_user(user),
    )


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return the authenticated user's profile and effective permissions."""
    return _serialize_user(current_user)


@router.post("/logout")
def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Record logout event in audit logs (stateless JWT client drops tokens)."""
    record_audit_log(
        db,
        action="auth.logout",
        resource_type="user",
        resource_id=current_user.id,
        actor=current_user,
        request=request,
    )
    return {"message": "Logged out successfully."}
