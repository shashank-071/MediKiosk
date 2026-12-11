"""Automated end-to-end tests for MediKiosk Streamlit Prototype."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import ai_summarizer
from src.database import (
    approve_clinical_summary,
    create_intake_record,
    create_patient,
    get_dashboard_metrics,
    init_db,
    list_patients,
    save_clinical_summary,
    save_medical_document,
    seed_synthetic_patients,
    update_verified_ocr,
)
from src.ocr_engine import extract_text_from_document, validate_and_store_file
from src.pdf_exporter import generate_summary_pdf_bytes
from src.sample_generator import ensure_sample_documents


def test_sqlite_seed_and_crud(tmp_path):
    db_path = tmp_path / "test_medikiosk.db"
    init_db(db_path)
    inserted = seed_synthetic_patients(db_path)
    assert inserted == 3
    assert seed_synthetic_patients(db_path) == 0  # idempotent

    patients = list_patients(search="Aarav", db_path=db_path)
    assert len(patients) == 1
    assert patients[0]["patient_uid"] == "MK-2026-100101"

    new_p = create_patient(
        full_name="Test Patient",
        date_of_birth="1995-03-10",
        gender="Female",
        phone="+91-90000-11111",
        blood_group="O+",
        db_path=db_path,
    )
    assert new_p["patient_uid"].startswith("MK-")

    intake = create_intake_record(
        patient_id=new_p["id"],
        visit_type="outpatient",
        triage_priority="routine",
        chief_complaint="Fever and cough for 2 days",
        symptoms=["Fever", "Cough"],
        medical_history="No major chronic illness.",
        existing_conditions=[],
        known_allergies=["Penicillin"],
        current_medications=["Paracetamol 500 mg SOS"],
        previous_treatments="None",
        vitals={"temperature_c": 38.0, "spo2_percent": 98},
        db_path=db_path,
    )
    assert intake["patient_id"] == new_p["id"]


def test_real_ocr_pdf_and_png(tmp_path):
    sample_dir = tmp_path / "samples"
    upload_dir = tmp_path / "uploads"
    files = ensure_sample_documents(sample_dir)
    assert len(files) == 3

    # 1. Digital PDF extraction via PyMuPDF
    pdf_file = files[0]
    stored_pdf = validate_and_store_file(pdf_file.name, pdf_file.read_bytes(), upload_dir=upload_dir)
    ocr_pdf = extract_text_from_document(stored_pdf.storage_path, stored_pdf.mime_type)
    assert ocr_pdf.engine_used == "pymupdf_direct"
    assert "Fasting Blood Glucose: 148 mg/dL" in ocr_pdf.raw_text

    # 2. Image OCR extraction via RapidOCR / Tesseract
    png_file = files[1]
    stored_png = validate_and_store_file(png_file.name, png_file.read_bytes(), upload_dir=upload_dir)
    ocr_png = extract_text_from_document(stored_png.storage_path, stored_png.mime_type)
    assert ocr_png.engine_used in {"rapidocr_onnxruntime", "tesseract_ocr"}
    assert "levothyroxine" in ocr_png.raw_text.lower()


def test_offline_fallback_and_gemini_flow_and_pdf_export(tmp_path, monkeypatch):
    db_path = tmp_path / "flow.db"
    upload_dir = tmp_path / "uploads"
    sample_dir = tmp_path / "samples"
    init_db(db_path)
    seed_synthetic_patients(db_path)
    files = ensure_sample_documents(sample_dir)

    patient = list_patients(search="Aarav", db_path=db_path)[0]
    stored = validate_and_store_file(files[0].name, files[0].read_bytes(), upload_dir=upload_dir)
    ocr_out = extract_text_from_document(stored.storage_path, stored.mime_type)

    doc_row = save_medical_document(
        patient_id=patient["id"],
        intake_record_id=None,
        original_filename=stored.original_filename,
        stored_filename=stored.stored_filename,
        storage_path=stored.storage_path,
        mime_type=stored.mime_type,
        file_size_bytes=stored.file_size_bytes,
        sha256_hash=stored.sha256_hash,
        document_type="lab_report",
        engine_used=ocr_out.engine_used,
        raw_ocr_text=ocr_out.raw_text,
        confidence_score=ocr_out.confidence_score,
        page_count=ocr_out.page_count,
        db_path=db_path,
    )
    verified_doc = update_verified_ocr(doc_row["id"], ocr_out.raw_text, db_path=db_path)
    assert verified_doc["is_verified"] == 1

    # Offline fallback summarization (when no API key)
    offline_res = ai_summarizer.summarize_patient_record(
        patient=patient,
        intake=None,
        documents=[verified_doc],
        api_key_override="",
        force_offline=False,
    )
    assert offline_res.generation_mode == "offline_fallback"
    assert any("148 mg/dL" in item for item in offline_res.structured_summary["important_laboratory_findings"])

    # Gemini API path (mocking only the external HTTP call for deterministic unit testing)
    mock_gemini_payload = dict(offline_res.structured_summary)
    mock_gemini_payload["patient_overview"] = "Gemini synthesized overview for Aarav Verma."
    monkeypatch.setattr(ai_summarizer, "_call_gemini", lambda *_args, **_kwargs: mock_gemini_payload)

    gemini_res = ai_summarizer.summarize_patient_record(
        patient=patient,
        intake=None,
        documents=[verified_doc],
        api_key_override="fake-test-key",
    )
    assert gemini_res.generation_mode == "gemini_api"
    assert gemini_res.structured_summary["patient_overview"].startswith("Gemini synthesized")

    # Save, Doctor Approve, and Export PDF
    saved_sum = save_clinical_summary(
        patient_id=patient["id"],
        intake_record_id=None,
        generation_mode=gemini_res.generation_mode,
        model_name=gemini_res.model_name,
        structured_summary=gemini_res.structured_summary,
        db_path=db_path,
    )
    approved = approve_clinical_summary(
        summary_id=saved_sum["id"],
        edited_summary=gemini_res.structured_summary,
        doctor_notes="Verified in outpatient clinic.",
        doctor_name="Dr. Ananya Sharma",
        doctor_registration_no="MCI-2018-44912",
        db_path=db_path,
    )
    assert approved["status"] == "approved"

    pdf_bytes = generate_summary_pdf_bytes(patient=patient, summary_record=approved)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1200

    metrics = get_dashboard_metrics(db_path)
    assert metrics["approved_summaries"] == 1
