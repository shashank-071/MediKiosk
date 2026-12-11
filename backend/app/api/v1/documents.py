"""Document upload, secure file serving, OCR extraction, and OCR verification endpoints."""

from datetime import datetime, timezone
from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_permission
from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.permissions import PermissionCode
from app.models.document import OCRResult, UploadedDocument
from app.models.medical_record import MedicalRecord
from app.models.patient import Patient
from app.models.user import User
from app.schemas.document import ALLOWED_DOCUMENT_TYPES, DocumentOut, OCRResultOut, OCRVerifyRequest
from app.services.ocr_service import OCREngineError, extract_document_text
from app.services.storage_service import delete_stored_file, validate_and_store_upload


router = APIRouter(prefix="/documents", tags=["Documents & OCR"])


def _run_and_persist_ocr(db: Session, doc: UploadedDocument) -> OCRResult:
    try:
        output = extract_document_text(doc.storage_path, doc.mime_type)
    except OCREngineError as exc:
        doc.processing_status = "ocr_failed"
        doc.processing_error = str(exc)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"OCR extraction failed: {exc}",
        ) from exc

    existing = db.execute(select(OCRResult).where(OCRResult.document_id == doc.id)).scalar_one_or_none()
    if existing:
        existing.engine_used = output.engine_used
        existing.raw_text = output.raw_text
        existing.confidence_score = output.confidence_score
        existing.page_count = output.page_count
        existing.preprocessing_notes = output.preprocessing_notes
        existing.is_verified = False
        existing.verified_text = None
        existing.verified_by = None
        existing.verified_at = None
        ocr_row = existing
    else:
        ocr_row = OCRResult(
            document_id=doc.id,
            engine_used=output.engine_used,
            raw_text=output.raw_text,
            confidence_score=output.confidence_score,
            page_count=output.page_count,
            preprocessing_notes=output.preprocessing_notes,
        )
        db.add(ocr_row)

    doc.processing_status = "ocr_completed"
    doc.processing_error = None
    db.commit()
    db.refresh(ocr_row)
    return ocr_row


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    patient_id: uuid.UUID = Form(...),
    medical_record_id: uuid.UUID | None = Form(default=None),
    document_type: str = Form(default="other"),
    file: UploadFile = File(...),
    current_user: User = Depends(require_permission(PermissionCode.DOCUMENT_UPLOAD)),
    db: Session = Depends(get_db),
) -> DocumentOut:
    """Validate, securely store, and run OCR extraction on a medical document."""
    doc_type = document_type.strip().lower()
    if doc_type not in ALLOWED_DOCUMENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"document_type must be one of {sorted(ALLOWED_DOCUMENT_TYPES)}",
        )

    patient = db.execute(
        select(Patient).where(Patient.id == patient_id, Patient.is_deleted.is_(False))
    ).scalar_one_or_none()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    if medical_record_id is not None:
        rec = db.execute(
            select(MedicalRecord).where(
                MedicalRecord.id == medical_record_id,
                MedicalRecord.patient_id == patient_id,
            )
        ).scalar_one_or_none()
        if not rec:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Medical record not found for this patient.",
            )

    stored = await validate_and_store_upload(file)
    doc = UploadedDocument(
        patient_id=patient_id,
        medical_record_id=medical_record_id,
        uploaded_by=current_user.id,
        original_filename=stored.original_filename,
        stored_filename=stored.stored_filename,
        storage_path=stored.storage_path,
        mime_type=stored.mime_type,
        file_size_bytes=stored.file_size_bytes,
        sha256_hash=stored.sha256_hash,
        document_type=doc_type,
        processing_status="uploaded",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    # Execute real OCR extraction immediately
    try:
        _run_and_persist_ocr(db, doc)
    except HTTPException:
        # Keep uploaded record marked ocr_failed so admin/user sees exact error
        db.refresh(doc)
        record_audit_log(
            db,
            action="document.upload_ocr_failed",
            resource_type="uploaded_document",
            resource_id=doc.id,
            actor=current_user,
            status="failure",
            request=request,
            details={"filename": doc.original_filename, "error": doc.processing_error},
        )
        return DocumentOut.model_validate(doc)

    db.refresh(doc)
    record_audit_log(
        db,
        action="document.upload_and_ocr",
        resource_type="uploaded_document",
        resource_id=doc.id,
        actor=current_user,
        request=request,
        details={
            "patient_id": str(patient_id),
            "filename": doc.original_filename,
            "engine": doc.ocr_result.engine_used if doc.ocr_result else None,
        },
    )
    return DocumentOut.model_validate(doc)


@router.get("", response_model=list[DocumentOut])
def list_documents(
    patient_id: uuid.UUID | None = Query(default=None),
    medical_record_id: uuid.UUID | None = Query(default=None),
    processing_status: str | None = Query(default=None),
    _current_user: User = Depends(require_permission(PermissionCode.DOCUMENT_READ)),
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    """List uploaded medical documents and their OCR extraction status."""
    stmt = (
        select(UploadedDocument)
        .options(joinedload(UploadedDocument.ocr_result))
        .where(UploadedDocument.is_deleted.is_(False))
        .order_by(UploadedDocument.created_at.desc())
    )
    if patient_id:
        stmt = stmt.where(UploadedDocument.patient_id == patient_id)
    if medical_record_id:
        stmt = stmt.where(UploadedDocument.medical_record_id == medical_record_id)
    if processing_status:
        stmt = stmt.where(UploadedDocument.processing_status == processing_status.strip().lower())

    rows = db.execute(stmt).scalars().all()
    return [DocumentOut.model_validate(r) for r in rows]


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: uuid.UUID,
    _current_user: User = Depends(require_permission(PermissionCode.DOCUMENT_READ)),
    db: Session = Depends(get_db),
) -> DocumentOut:
    """Get metadata and OCR text for a single document."""
    doc = db.execute(
        select(UploadedDocument)
        .options(joinedload(UploadedDocument.ocr_result))
        .where(UploadedDocument.id == document_id, UploadedDocument.is_deleted.is_(False))
    ).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return DocumentOut.model_validate(doc)


@router.get("/{document_id}/file")
def download_document_file(
    document_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.DOCUMENT_READ)),
    db: Session = Depends(get_db),
):
    """Stream the original uploaded file securely after RBAC verification."""
    doc = db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == document_id, UploadedDocument.is_deleted.is_(False)
        )
    ).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    path = Path(doc.storage_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file missing from disk.")

    record_audit_log(
        db,
        action="document.view_file",
        resource_type="uploaded_document",
        resource_id=doc.id,
        actor=current_user,
        request=request,
    )
    return FileResponse(
        path=str(path),
        media_type=doc.mime_type,
        filename=doc.original_filename,
        content_disposition_type="inline",
    )


@router.post("/{document_id}/reprocess-ocr", response_model=OCRResultOut)
def reprocess_ocr(
    document_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.DOCUMENT_UPLOAD)),
    db: Session = Depends(get_db),
) -> OCRResultOut:
    """Re-run OCR extraction on an uploaded document."""
    doc = db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == document_id, UploadedDocument.is_deleted.is_(False)
        )
    ).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    ocr_row = _run_and_persist_ocr(db, doc)
    record_audit_log(
        db,
        action="document.reprocess_ocr",
        resource_type="uploaded_document",
        resource_id=doc.id,
        actor=current_user,
        request=request,
    )
    return OCRResultOut.model_validate(ocr_row)


@router.put("/{document_id}/ocr", response_model=OCRResultOut)
def verify_ocr_text(
    document_id: uuid.UUID,
    payload: OCRVerifyRequest,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.OCR_VERIFY)),
    db: Session = Depends(get_db),
) -> OCRResultOut:
    """Review, correct, and mark extracted OCR text as verified."""
    doc = db.execute(
        select(UploadedDocument)
        .options(joinedload(UploadedDocument.ocr_result))
        .where(UploadedDocument.id == document_id, UploadedDocument.is_deleted.is_(False))
    ).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    if not doc.ocr_result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No OCR result exists for this document yet.",
        )

    ocr = doc.ocr_result
    ocr.verified_text = payload.verified_text
    ocr.is_verified = True
    ocr.verified_by = current_user.id
    ocr.verified_at = datetime.now(timezone.utc)
    doc.processing_status = "ocr_verified"
    db.commit()
    db.refresh(ocr)

    record_audit_log(
        db,
        action="ocr.verify",
        resource_type="ocr_result",
        resource_id=ocr.id,
        actor=current_user,
        request=request,
        details={"document_id": str(doc.id)},
    )
    return OCRResultOut.model_validate(ocr)


@router.delete("/{document_id}", status_code=status.HTTP_200_OK)
def delete_document(
    document_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_permission(PermissionCode.DOCUMENT_DELETE)),
    db: Session = Depends(get_db),
) -> dict:
    """Soft-delete document metadata and purge the underlying file from disk."""
    doc = db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == document_id, UploadedDocument.is_deleted.is_(False)
        )
    ).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    delete_stored_file(doc.storage_path)
    doc.is_deleted = True
    db.commit()

    record_audit_log(
        db,
        action="document.delete",
        resource_type="uploaded_document",
        resource_id=doc.id,
        actor=current_user,
        request=request,
        details={"filename": doc.original_filename},
    )
    return {"message": "Document deleted and file purged from storage."}
