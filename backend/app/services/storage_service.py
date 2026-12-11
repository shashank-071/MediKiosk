"""Secure file validation, hashing, and isolated storage service."""

from dataclasses import dataclass
import hashlib
import io
from pathlib import Path
import uuid

from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError

from app.core.config import get_settings


MIME_BY_EXTENSION = {
    "pdf": "application/pdf",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
}


@dataclass
class StoredFileInfo:
    original_filename: str
    stored_filename: str
    storage_path: str
    mime_type: str
    file_size_bytes: int
    sha256_hash: str
    extension: str


def _validate_magic_bytes(content: bytes, ext: str) -> None:
    """Verify actual file signature matches the declared extension."""
    if ext == "pdf":
        if not content.lstrip()[:8].startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match a valid PDF header.",
            )
        return

    try:
        with Image.open(io.BytesIO(content)) as img:
            img.verify()
            fmt = (img.format or "").upper()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is corrupted or unreadable.",
        ) from exc

    if ext in {"jpg", "jpeg"} and fmt != "JPEG":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File signature does not match JPEG image format.",
        )
    if ext == "png" and fmt != "PNG":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File signature does not match PNG image format.",
        )


async def validate_and_store_upload(upload: UploadFile) -> StoredFileInfo:
    """Read, validate, hash, and store an uploaded document under an unguessable UUID name."""
    settings = get_settings()
    raw_name = Path(upload.filename or "document").name
    if "." not in raw_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must include a valid extension (pdf, jpg, jpeg, png).",
        )

    ext = raw_name.rsplit(".", 1)[-1].lower()
    if ext not in settings.allowed_extensions_set:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '.{ext}'. Allowed: {sorted(settings.allowed_extensions_set)}",
        )

    content = await upload.read()
    size_bytes = len(content)
    if size_bytes == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if size_bytes > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    _validate_magic_bytes(content, ext)

    sha256_hash = hashlib.sha256(content).hexdigest()
    stored_filename = f"{uuid.uuid4().hex}.{ext}"
    dest_dir = settings.upload_path.resolve()
    dest_path = (dest_dir / stored_filename).resolve()
    if dest_dir not in dest_path.parents:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage path.")

    dest_path.write_bytes(content)

    return StoredFileInfo(
        original_filename=raw_name[:255],
        stored_filename=stored_filename,
        storage_path=str(dest_path),
        mime_type=MIME_BY_EXTENSION[ext],
        file_size_bytes=size_bytes,
        sha256_hash=sha256_hash,
        extension=ext,
    )


def delete_stored_file(storage_path: str) -> None:
    """Safely remove a stored file from disk if it exists within upload_path."""
    settings = get_settings()
    base = settings.upload_path.resolve()
    target = Path(storage_path).resolve()
    if base in target.parents and target.exists() and target.is_file():
        target.unlink()
