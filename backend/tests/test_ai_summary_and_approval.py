"""AI medical summary generation, doctor approval, and PDF export tests."""

import json

from app.core.config import get_settings
from app.services import ai_service
from tests.conftest import auth_headers


def test_ai_summary_requires_real_configuration(test_env):
    client, _sm, _up = test_env
    settings = get_settings()
    doc_headers = auth_headers(client, settings.DEMO_DOCTOR_EMAIL, settings.DEMO_DOCTOR_PASSWORD)
    patient_id = client.get("/api/v1/patients", headers=doc_headers).json()["items"][0]["id"]

    # Without GEMINI_API_KEY / GROQ_API_KEY / running Ollama, service returns explicit 503 (never fake summaries)
    resp = client.post(
        "/api/v1/summaries/generate",
        headers=doc_headers,
        json={"patient_id": patient_id, "provider_override": "gemini"},
    )
    assert resp.status_code == 503


def test_end_to_end_summary_approval_and_pdf_export(test_env, monkeypatch):
    client, _sm, _up = test_env
    settings = get_settings()
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    get_settings.cache_clear()

    sample_llm_json = {
        "patient_overview": "48-year-old male presenting for outpatient evaluation of dry cough and low-grade fever.",
        "medical_history": "History of Type 2 Diabetes Mellitus diagnosed in 2020 and appendectomy in 2012.",
        "reported_symptoms": ["Dry cough", "Low-grade fever", "Fatigue"],
        "existing_medical_conditions": ["Type 2 Diabetes Mellitus", "Mild Hypertension"],
        "current_medications": ["Metformin 500 mg twice daily", "Amlodipine 5 mg once daily"],
        "known_allergies": ["Penicillin (skin rash)"],
        "important_laboratory_findings": ["No verified lab reports uploaded yet in this test fixture."],
        "previous_treatments": ["Outpatient glycemic management and dietary counseling."],
        "relevant_clinical_observations": ["Temp 37.9 C, BP 134/84, HR 86 bpm, SpO2 97%"],
        "missing_or_uncertain_information": ["No diagnostic imaging or recent lab reports attached."],
        "extracted_facts_citations": ["[Intake Form] Vitals, allergies, and current medications"],
        "clinical_disclaimer": (
            "AI-assisted synthesis of patient intake and uploaded documents. "
            "Not a medical diagnosis or treatment recommendation. Requires licensed physician verification."
        ),
    }

    monkeypatch.setattr(
        ai_service,
        "_call_gemini",
        lambda *_args, **_kwargs: json.dumps(sample_llm_json),
    )

    staff_headers = auth_headers(client, settings.DEMO_STAFF_EMAIL, settings.DEMO_STAFF_PASSWORD)
    doc_headers = auth_headers(client, settings.DEMO_DOCTOR_EMAIL, settings.DEMO_DOCTOR_PASSWORD)
    patient_id = client.get("/api/v1/patients", headers=doc_headers).json()["items"][0]["id"]

    # Generate summary (doctor)
    gen_resp = client.post(
        "/api/v1/summaries/generate",
        headers=doc_headers,
        json={"patient_id": patient_id},
    )
    assert gen_resp.status_code == 201, gen_resp.text
    summary = gen_resp.json()
    assert summary["status"] == "pending_review"
    assert summary["provider"] == "gemini"

    # Cannot export PDF before doctor approval
    pre_export = client.get(f"/api/v1/summaries/{summary['id']}/export-pdf", headers=doc_headers)
    assert pre_export.status_code == 400

    # Staff cannot approve summary
    edited = dict(summary["structured_summary"])
    edited["relevant_clinical_observations"].append("Doctor reviewed vitals in clinic.")
    assert (
        client.post(
            f"/api/v1/summaries/{summary['id']}/approve",
            headers=staff_headers,
            json={"final_summary": edited, "doctor_notes": "Attempt by staff"},
        ).status_code
        == 403
    )

    # Doctor approves summary
    app_resp = client.post(
        f"/api/v1/summaries/{summary['id']}/approve",
        headers=doc_headers,
        json={"final_summary": edited, "doctor_notes": "Reviewed with patient; advised CBC/CRP review."},
    )
    assert app_resp.status_code == 200, app_resp.text
    approved = app_resp.json()
    assert approved["status"] == "approved"
    assert approved["approved_summary"]["edits_made"] is True

    # Export PDF succeeds and returns valid PDF bytes
    pdf_resp = client.get(f"/api/v1/summaries/{summary['id']}/export-pdf", headers=doc_headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")
