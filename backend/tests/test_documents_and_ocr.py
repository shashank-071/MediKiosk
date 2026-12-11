"""Document upload validation, real digital PDF + image OCR extraction, and verification tests."""

import io

from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas

from app.core.config import get_settings
from app.services.ocr_service import resolve_tesseract_cmd
from tests.conftest import auth_headers


def _make_sample_pdf_bytes(text: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.setFont("Helvetica", 12)
    c.drawString(50, 750, text)
    c.drawString(50, 730, "Hemoglobin: 14.1 g/dL | WBC: 7800 /uL | Known Allergies: Penicillin")
    c.save()
    return buf.getvalue()


def _make_sample_png_bytes(text: str) -> bytes:
    img = Image.new("RGB", (1100, 260), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=28)
    draw.text((40, 80), text, fill=(0, 0, 0), font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_upload_security_and_digital_pdf_ocr(test_env):
    client, _sm, _up = test_env
    settings = get_settings()
    staff_headers = auth_headers(client, settings.DEMO_STAFF_EMAIL, settings.DEMO_STAFF_PASSWORD)

    patients = client.get("/api/v1/patients", headers=staff_headers).json()["items"]
    patient_id = patients[0]["id"]

    # Reject disallowed extension
    bad_ext = client.post(
        "/api/v1/documents/upload",
        headers=staff_headers,
        data={"patient_id": patient_id, "document_type": "other"},
        files={"file": ("payload.exe", b"MZ-not-allowed", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Reject spoofed PDF (wrong magic bytes)
    spoof_pdf = client.post(
        "/api/v1/documents/upload",
        headers=staff_headers,
        data={"patient_id": patient_id, "document_type": "lab_report"},
        files={"file": ("fake.pdf", b"<html>not a pdf</html>", "application/pdf")},
    )
    assert spoof_pdf.status_code == 400

    # Upload valid digital PDF -> PyMuPDF extracts actual text
    pdf_bytes = _make_sample_pdf_bytes("Patient Lab Report: Fasting Glucose 148 mg/dL")
    up_resp = client.post(
        "/api/v1/documents/upload",
        headers=staff_headers,
        data={"patient_id": patient_id, "document_type": "lab_report"},
        files={"file": ("lab_report.pdf", pdf_bytes, "application/pdf")},
    )
    assert up_resp.status_code == 201, up_resp.text
    doc = up_resp.json()
    assert doc["processing_status"] == "ocr_completed"
    assert doc["ocr_result"]["engine_used"] == "pymupdf_direct"
    assert "Fasting Glucose 148 mg/dL" in doc["ocr_result"]["raw_text"]

    # Verify and correct OCR text
    ver_resp = client.put(
        f"/api/v1/documents/{doc['id']}/ocr",
        headers=staff_headers,
        json={"verified_text": "Verified: Fasting Glucose 148 mg/dL; Hb 14.1 g/dL."},
    )
    assert ver_resp.status_code == 200
    assert ver_resp.json()["is_verified"] is True

    # Secure file retrieval requires auth
    assert client.get(f"/api/v1/documents/{doc['id']}/file").status_code == 401
    file_resp = client.get(f"/api/v1/documents/{doc['id']}/file", headers=staff_headers)
    assert file_resp.status_code == 200
    assert file_resp.content.startswith(b"%PDF-")


def test_image_ocr_with_tesseract(test_env):
    if not resolve_tesseract_cmd():
        import pytest
        pytest.skip("Tesseract OCR binary not installed in this environment")

    client, _sm, _up = test_env
    settings = get_settings()
    staff_headers = auth_headers(client, settings.DEMO_STAFF_EMAIL, settings.DEMO_STAFF_PASSWORD)
    patient_id = client.get("/api/v1/patients", headers=staff_headers).json()["items"][0]["id"]

    png_bytes = _make_sample_png_bytes("Rx: Metformin 500mg twice daily")
    up_resp = client.post(
        "/api/v1/documents/upload",
        headers=staff_headers,
        data={"patient_id": patient_id, "document_type": "prescription"},
        files={"file": ("rx.png", png_bytes, "image/png")},
    )
    assert up_resp.status_code == 201, up_resp.text
    doc = up_resp.json()
    assert doc["processing_status"] == "ocr_completed"
    assert doc["ocr_result"]["engine_used"] == "tesseract_ocr"
    assert "metformin" in doc["ocr_result"]["raw_text"].lower()
