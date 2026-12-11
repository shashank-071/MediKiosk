"""Hybrid OCR engine for digital PDFs, scanned PDFs, and medical images."""

from dataclasses import dataclass
import hashlib
import io
import os
from pathlib import Path
import shutil
import uuid

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
import pymupdf
import pytesseract

from src.config import get_config


MIN_DIRECT_PDF_CHARS = 30
ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}
MIME_BY_EXTENSION = {
    "pdf": "application/pdf",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
}

_RAPID_OCR_INSTANCE = None


@dataclass
class OCRResultData:
    engine_used: str
    raw_text: str
    confidence_score: float | None
    page_count: int
    notes: str


@dataclass
class SavedUpload:
    original_filename: str
    stored_filename: str
    storage_path: str
    mime_type: str
    file_size_bytes: int
    sha256_hash: str


def _get_rapidocr():
    global _RAPID_OCR_INSTANCE
    if _RAPID_OCR_INSTANCE is None:
        from rapidocr_onnxruntime import RapidOCR

        _RAPID_OCR_INSTANCE = RapidOCR()
    return _RAPID_OCR_INSTANCE


def resolve_tesseract_cmd() -> str | None:
    cfg = get_config()
    if cfg.tesseract_cmd and Path(cfg.tesseract_cmd).exists():
        return cfg.tesseract_cmd
    on_path = shutil.which("tesseract")
    if on_path:
        return on_path
    for candidate in (
        Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        Path(os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe")),
    ):
        if candidate.exists():
            return str(candidate)
    return None


def validate_and_store_file(filename: str, raw_bytes: bytes, upload_dir: Path | None = None) -> SavedUpload:
    """Validate file extension, magic bytes, and size, then write under UUID filename."""
    cfg = get_config()
    clean_name = Path(filename or "document").name
    if "." not in clean_name:
        raise ValueError("File must have an extension (.pdf, .jpg, .jpeg, .png).")
    ext = clean_name.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file type '.{ext}'. Allowed: PDF, JPG, JPEG, PNG.")
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(raw_bytes) > cfg.max_upload_bytes:
        raise ValueError("File exceeds maximum upload limit.")

    if ext == "pdf":
        if not raw_bytes.lstrip()[:8].startswith(b"%PDF-"):
            raise ValueError("Invalid PDF signature.")
    else:
        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                img.verify()
                fmt = (img.format or "").upper()
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise ValueError("Uploaded image is corrupted or unreadable.") from exc
        if ext in {"jpg", "jpeg"} and fmt != "JPEG":
            raise ValueError("File content does not match JPEG format.")
        if ext == "png" and fmt != "PNG":
            raise ValueError("File content does not match PNG format.")

    target_dir = (upload_dir or cfg.upload_dir).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid.uuid4().hex}.{ext}"
    dest = (target_dir / stored_filename).resolve()
    dest.write_bytes(raw_bytes)

    return SavedUpload(
        original_filename=clean_name[:255],
        stored_filename=stored_filename,
        storage_path=str(dest),
        mime_type=MIME_BY_EXTENSION[ext],
        file_size_bytes=len(raw_bytes),
        sha256_hash=hashlib.sha256(raw_bytes).hexdigest(),
    )


def _preprocess_image(pil_img: Image.Image) -> np.ndarray:
    transposed = ImageOps.exif_transpose(pil_img).convert("RGB")
    rgb = np.array(transposed)
    h, w = rgb.shape[:2]
    if w < 1200:
        scale = 1200.0 / max(w, 1)
        rgb = cv2.resize(rgb, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    denoised = cv2.fastNlMeansDenoising(gray, h=8)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)
    return cv2.cvtColor(enhanced, cv2.COLOR_GRAY2RGB)


def _ocr_image_bytes(img_bytes: bytes) -> tuple[str, float | None, str]:
    with Image.open(io.BytesIO(img_bytes)) as pil_img:
        preprocessed_rgb = _preprocess_image(pil_img)

    tesseract_cmd = resolve_tesseract_cmd()
    if tesseract_cmd:
        try:
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
            gray = cv2.cvtColor(preprocessed_rgb, cv2.COLOR_RGB2GRAY)
            data = pytesseract.image_to_data(
                gray, config="--oem 3 --psm 6", output_type=pytesseract.Output.DICT
            )
            confs = []
            for i, word in enumerate(data.get("text", [])):
                if (word or "").strip():
                    try:
                        c = float(data["conf"][i])
                        if c >= 0:
                            confs.append(c)
                    except (TypeError, ValueError):
                        pass
            text = pytesseract.image_to_string(gray, config="--oem 3 --psm 6").strip()
            if text:
                mean_conf = round(sum(confs) / len(confs), 2) if confs else None
                return text, mean_conf, "tesseract_ocr"
        except Exception:
            pass

    # Pure-Python RapidOCR (ONNX) — works cross-platform and as fallback
    ocr = _get_rapidocr()
    result, _elapsed = ocr(preprocessed_rgb)
    if not result:
        return "", None, "rapidocr_onnxruntime"

    lines: list[str] = []
    confs: list[float] = []
    for item in result:
        if len(item) >= 3:
            text_line = str(item[1]).strip()
            score = float(item[2]) * 100.0
            if text_line:
                lines.append(text_line)
                confs.append(score)
    mean_conf = round(sum(confs) / len(confs), 2) if confs else None
    return "\n".join(lines), mean_conf, "rapidocr_onnxruntime"


def extract_text_from_document(file_path: str, mime_type: str) -> OCRResultData:
    """Extract text from a PDF (direct or scanned) or an image file."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Document not found: {file_path}")

    if mime_type == "application/pdf":
        direct_pages = 0
        ocr_pages = 0
        page_texts: list[str] = []
        confs: list[float] = []
        engines: set[str] = set()

        with pymupdf.open(str(path)) as doc:
            page_count = len(doc)
            for idx, page in enumerate(doc, start=1):
                direct_text = (page.get_text("text") or "").strip()
                if len("".join(direct_text.split())) >= MIN_DIRECT_PDF_CHARS:
                    direct_pages += 1
                    engines.add("pymupdf_direct")
                    page_texts.append(f"--- Page {idx} ---\n{direct_text}")
                    confs.append(99.5)
                else:
                    ocr_pages += 1
                    pix = page.get_pixmap(dpi=250, alpha=False)
                    txt, conf, eng = _ocr_image_bytes(pix.tobytes("png"))
                    engines.add(eng)
                    page_texts.append(f"--- Page {idx} (Scanned OCR) ---\n{txt}")
                    if conf is not None:
                        confs.append(conf)

        if direct_pages > 0 and ocr_pages == 0:
            engine_used = "pymupdf_direct"
        elif ocr_pages > 0 and direct_pages == 0:
            engine_used = next(iter(engines))
        else:
            engine_used = "hybrid"

        avg_conf = round(sum(confs) / len(confs), 2) if confs else None
        return OCRResultData(
            engine_used=engine_used,
            raw_text="\n\n".join(page_texts).strip(),
            confidence_score=avg_conf,
            page_count=page_count,
            notes=f"Digital pages: {direct_pages}, Scanned OCR pages: {ocr_pages}",
        )

    txt, conf, eng = _ocr_image_bytes(path.read_bytes())
    return OCRResultData(
        engine_used=eng,
        raw_text=txt,
        confidence_score=conf,
        page_count=1,
        notes="Preprocessed image with EXIF normalization, denoising, and CLAHE contrast.",
    )
