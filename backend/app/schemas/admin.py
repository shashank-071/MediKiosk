"""Admin statistics, role permissions, and audit log schemas."""

from datetime import datetime
import uuid

from pydantic import BaseModel


class AuditLogOut(BaseModel):
    id: uuid.UUID
    actor_user_id: uuid.UUID | None = None
    actor_email: str | None = None
    actor_role: str
    action: str
    resource_type: str
    resource_id: str | None = None
    status: str
    ip_address: str | None = None
    details: dict
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditLogListResponse(BaseModel):
    items: list[AuditLogOut]
    total: int
    page: int
    page_size: int


class RolePermissionUpdate(BaseModel):
    permission_codes: list[str]


class RoleOut(BaseModel):
    id: int
    name: str
    description: str
    permissions: list[str]


class PermissionOut(BaseModel):
    id: int
    code: str
    description: str


class AdminStatsOut(BaseModel):
    total_patients: int
    total_medical_records: int
    pending_review_records: int
    total_documents: int
    documents_ocr_completed: int
    documents_ocr_verified: int
    documents_failed: int
    total_ai_summaries: int
    approved_summaries: int
    total_users: int
    active_doctors: int
    recent_registrations_7d: int
