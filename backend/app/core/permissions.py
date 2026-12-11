"""Canonical RBAC roles and granular permission definitions."""

from typing import Final


class RoleName:
    ADMIN: Final[str] = "admin"
    DOCTOR: Final[str] = "doctor"
    KIOSK_STAFF: Final[str] = "kiosk_staff"


class PermissionCode:
    PATIENT_CREATE: Final[str] = "patient:create"
    PATIENT_READ: Final[str] = "patient:read"
    PATIENT_UPDATE: Final[str] = "patient:update"
    PATIENT_DELETE: Final[str] = "patient:delete"

    RECORD_CREATE: Final[str] = "record:create"
    RECORD_READ: Final[str] = "record:read"
    RECORD_UPDATE: Final[str] = "record:update"

    DOCUMENT_UPLOAD: Final[str] = "document:upload"
    DOCUMENT_READ: Final[str] = "document:read"
    DOCUMENT_DELETE: Final[str] = "document:delete"
    OCR_VERIFY: Final[str] = "ocr:verify"

    SUMMARY_GENERATE: Final[str] = "summary:generate"
    SUMMARY_READ: Final[str] = "summary:read"
    SUMMARY_APPROVE: Final[str] = "summary:approve"
    SUMMARY_EXPORT: Final[str] = "summary:export"

    ADMIN_USERS_MANAGE: Final[str] = "admin:users"
    ADMIN_ROLES_MANAGE: Final[str] = "admin:roles"
    ADMIN_AUDIT_VIEW: Final[str] = "admin:audit"
    ADMIN_STATS_VIEW: Final[str] = "admin:stats"


PERMISSION_DESCRIPTIONS: Final[dict[str, str]] = {
    PermissionCode.PATIENT_CREATE: "Register new patients",
    PermissionCode.PATIENT_READ: "View patient demographics and search records",
    PermissionCode.PATIENT_UPDATE: "Update patient demographics",
    PermissionCode.PATIENT_DELETE: "Soft-delete patient records",
    PermissionCode.RECORD_CREATE: "Create patient intake and medical records",
    PermissionCode.RECORD_READ: "View patient medical intake history",
    PermissionCode.RECORD_UPDATE: "Update intake records and assign doctors",
    PermissionCode.DOCUMENT_UPLOAD: "Upload medical documents",
    PermissionCode.DOCUMENT_READ: "View uploaded medical documents and OCR text",
    PermissionCode.DOCUMENT_DELETE: "Delete uploaded medical documents",
    PermissionCode.OCR_VERIFY: "Review and correct OCR extracted text",
    PermissionCode.SUMMARY_GENERATE: "Generate AI-assisted medical summaries",
    PermissionCode.SUMMARY_READ: "View AI and approved medical summaries",
    PermissionCode.SUMMARY_APPROVE: "Edit and approve final medical summaries",
    PermissionCode.SUMMARY_EXPORT: "Export approved summaries as PDF",
    PermissionCode.ADMIN_USERS_MANAGE: "Create, activate, deactivate, and manage users and doctors",
    PermissionCode.ADMIN_ROLES_MANAGE: "Manage roles and role permissions",
    PermissionCode.ADMIN_AUDIT_VIEW: "View immutable system audit logs",
    PermissionCode.ADMIN_STATS_VIEW: "View hospital registration and processing statistics",
}


DEFAULT_ROLE_PERMISSIONS: Final[dict[str, list[str]]] = {
    RoleName.KIOSK_STAFF: [
        PermissionCode.PATIENT_CREATE,
        PermissionCode.PATIENT_READ,
        PermissionCode.PATIENT_UPDATE,
        PermissionCode.RECORD_CREATE,
        PermissionCode.RECORD_READ,
        PermissionCode.DOCUMENT_UPLOAD,
        PermissionCode.DOCUMENT_READ,
        PermissionCode.OCR_VERIFY,
    ],
    RoleName.DOCTOR: [
        PermissionCode.PATIENT_CREATE,
        PermissionCode.PATIENT_READ,
        PermissionCode.PATIENT_UPDATE,
        PermissionCode.RECORD_CREATE,
        PermissionCode.RECORD_READ,
        PermissionCode.RECORD_UPDATE,
        PermissionCode.DOCUMENT_UPLOAD,
        PermissionCode.DOCUMENT_READ,
        PermissionCode.OCR_VERIFY,
        PermissionCode.SUMMARY_GENERATE,
        PermissionCode.SUMMARY_READ,
        PermissionCode.SUMMARY_APPROVE,
        PermissionCode.SUMMARY_EXPORT,
    ],
    RoleName.ADMIN: list(PERMISSION_DESCRIPTIONS.keys()),
}
