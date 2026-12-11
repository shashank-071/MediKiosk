"""Hybrid OCR and PDF text extraction service (PyMuPDF + OpenCV + Tesseract)."""

from dataclasses import dataclass
import io
import os
from pathlib import Path
import shutil

import cv2
import fitz  # PyMuPDF
import numpy as np
from PIL import Image, ImageOps
import pytesseract

from app.core.config import get_settings


MIN_DIRECT_PDF_CHARS = 30


class OCREngineError(RuntimeError):
    """Raised when OCR extraction cannot complete."""


@dataclass
class OCRExtractionOutput:
    engine_used: str
    raw_text: str
    confidence_score: float | None
    page_count: int
    preprocessing_notes: str


def resolve_tesseract_cmd() -> str | None:
    """Locate the Tesseract OCR executable across config, PATH, and standard Windows paths."""
    settings = get_settings()
    if settings.TESSERACT_CMD and Path(settings.TESSERACT_CMD).exists():
        return settings.TESSERACT_CMD

    on_path = shutil.which("tesseract")
    if on_path:
        return on_path

    candidates = [
        Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        Path(os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe")),
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return None


def _configure_tesseract() -> str:
    cmd = resolve_tesseract_cmd()
    if not cmd:
        raise OCREngineError(
            "Tesseract OCR executable not found. Install Tesseract OCR or set TESSERACT_CMD."
        )
    pytesseract.pytesseract.tesseract_cmd = cmd
    return cmd


def _ocr_np_image(img_gray: np.ndarray, psm: int = 6) -> tuple[str, float | None]:
    """Run Tesseract OCR on a grayscale/binary NumPy image and compute mean confidence."""
    config = f"--oem 3 --psm {psm}"
    data = pytesseract.image_to_data(img_gray, config=config, output_type=pytesseract.Output.DICT)
    words: list[str] = []
    confidences: list[float] = []

    n = len(data.get("text", []))
    for i in range(n):
        word = (data["text"][i] or "").strip()
        try:
            conf = float(data["conf"][i])
        except (TypeError, ValueError):
            conf = -1.0
        if word:
            words.append(word)
        if conf >= 0 and word:
            confidences.append(conf)

    text = pytesseract.image_to_string(img_gray, config=config).strip()
    if not text and words:
        text = " ".join(words)
    mean_conf = round(sum(confidences) / len(confidences), 2) if confidences else None
    return text, mean_conf


def _preprocess_for_ocr(pil_image: Image.Image) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Prepare both clean grayscale and enhanced adaptive-thresholded variants."""
    notes: list[str] = []
    transposed = ImageOps.exif_transpose(pil_image).convert("RGB")
    rgb = np.array(transposed)

    height, width = rgb.shape[:2]
    if width < 1200:
        scale = 1200.0 / max(width, 1)
        rgb = cv2.resize(
            rgb,
            (int(width * scale), int(height * scale)),
            interpolation=cv2.INTER_CUBIC,
        )
        notes.append(f"upscaled_{scale:.2f}x")

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    denoised = cv2.fastNlMeansDenoising(gray, h=10)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)
    thresh = cv2.adaptiveThreshold(
        enhanced,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11,
    )
    notes.extend(["exif_normalized", "denoised", "clahe_contrast", "adaptive_threshold"])
    return enhanced, thresh, notes


def _extract_image_bytes(image_bytes: bytes) -> tuple[str, float | None, str]:
    """Run Tesseract OCR on image bytes, choosing the highest-quality preprocessing variant."""
    _configure_tesseract()
    with Image.open(io.BytesIO(image_bytes)) as img:
        enhanced, thresh, notes = _preprocess_for_ocr(img)

    text_enh, conf_enh = _ocr_np_image(enhanced)
    text_thr, conf_thr = _ocr_np_image(thresh)

    score_enh = (conf_enh or 0.0) + (5.0 if len(text_enh) >= len(text_thr) else 0.0)
    score_thr = (conf_thr or 0.0) + (5.0 if len(text_thr) > len(text_enh) else 0.0)

    if score_thr > score_enh and text_thr:
        return text_thr, conf_thr, ", ".join(notes + ["selected=adaptive_threshold"])
    return text_enh or text_thr, conf_enh if text_enh else conf_thr, ", ".join(
        notes + ["selected=clahe_grayscale"]
    )


def extract_document_text(file_path: str, mime_type: str) -> OCRExtractionOutput:
    """Extract text from PDF (direct + scanned fallback) or image files."""
    path = Path(file_path)
    if not path.exists():
        raise OCREngineError(f"Stored file not found: {file_path}")

    settings = get_settings()

    if mime_type == "application/pdf":
        direct_pages = 0
        ocr_pages = 0
        page_texts: list[str] = []
        confidences: list[float] = []
        notes: list[str] = []

        with fitz.open(str(path)) as doc:
            page_count = len(doc)
            for idx, page in enumerate(doc, start=1):
                direct_text = (page.get_text("text") or "").strip()
                non_ws_len = len("".join(direct_text.split()))
                if non_ws_len >= MIN_DIRECT_PDF_CHARS:
                    direct_pages += 1
                    page_texts.append(f"--- Page {idx} ---\n{direct_text}")
                    confidences.append(99.5)
                else:
                    ocr_pages += 1
                    pix = page.get_pixmap(dpi=settings.OCR_DPI, alpha=False)
                    img_bytes = pix.tobytes("png")
                    ocr_text, conf, page_note = _extract_image_bytes(img_bytes)
                    page_texts.append(f"--- Page {idx} (OCR) ---\n{ocr_text}")
                    if conf is not None:
                        confidences.append(conf)
                    notes.append(f"page_{idx}: {page_note}")

        if direct_pages > 0 and ocr_pages == 0:
            engine_used = "pymupdf_direct"
            summary_note = f"Extracted selectable digital text directly from {direct_pages} page(s)."
        elif ocr_pages > 0 and direct_pages == 0:
            engine_used = "tesseract_ocr"
            summary_note = f"Rendered {ocr_pages} scanned PDF page(s) at {settings.OCR_DPI} DPI. " + "; ".join(notes)
        else:
            engine_used = "hybrid"
            summary_note = (
                f"Hybrid PDF: {direct_pages} digital page(s), {ocr_pages} scanned OCR page(s). "
                + "; ".join(notes)
            )

        avg_conf = round(sum(confidences) / len(confidences), 2) if confidences else None
        return OCRExtractionOutput(
            engine_used=engine_used,
            raw_text="\n\n".join(page_texts).strip(),
            confidence_score=avg_conf,
            page_count=page_count,
            preprocessing_notes=summary_note[:1000],
        )

    image_bytes = path.read_bytes()
    text, conf, note = _extract_image_bytes(image_bytes)
    return OCRExtractionOutput(
        engine_used="tesseract_ocr",
        raw_text=text,
        confidence_score=conf,
        page_count=1,
        preprocessing_notes=note[:1000],
    )
