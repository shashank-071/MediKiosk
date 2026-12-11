"""MediKiosk (SIH26047) — AI-Assisted Patient Intake & Medical Record Summarization Prototype."""

from datetime import date
import json
from pathlib import Path

import streamlit as st

from src.ai_summarizer import summarize_patient_record
from src.config import get_config
from src.database import (
    approve_clinical_summary,
    create_intake_record,
    create_patient,
    get_dashboard_metrics,
    get_patient,
    init_db,
    list_clinical_summaries,
    list_intake_records,
    list_medical_documents,
    list_patients,
    save_clinical_summary,
    save_medical_document,
    seed_synthetic_patients,
    update_verified_ocr,
)
from src.ocr_engine import extract_text_from_document, resolve_tesseract_cmd, validate_and_store_file
from src.pdf_exporter import generate_summary_pdf_bytes
from src.sample_generator import ensure_sample_documents


st.set_page_config(
    page_title="MediKiosk | Clinical Intake & AI Summary",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .mk-banner {
            background: linear-gradient(120deg, #0F4C5C 0%, #0D9488 100%);
            color: #FFFFFF;
            padding: 1.25rem 1.5rem;
            border-radius: 14px;
            margin-bottom: 1.25rem;
            box-shadow: 0 4px 14px rgba(15, 76, 92, 0.16);
        }
        .mk-banner h1 {
            margin: 0;
            font-size: 1.6rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: #FFFFFF;
        }
        .mk-banner p {
            margin: 0.35rem 0 0 0;
            font-size: 0.9rem;
            color: #CCFBF1;
        }
        .mk-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 1rem 1.2rem;
            margin-bottom: 0.75rem;
        }
        .mk-pill {
            display: inline-block;
            padding: 0.2rem 0.65rem;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
        }
        .mk-pill-green { background: #ECFDF5; color: #065F46; border: 1px solid #A7F3D0; }
        .mk-pill-amber { background: #FFFBEB; color: #92400E; border: 1px solid #FDE68A; }
        .mk-pill-blue  { background: #EFF6FF; color: #1E40AF; border: 1px solid #BFDBFE; }
    </style>
    """,
    unsafe_allow_html=True,
)


def bootstrap() -> None:
    init_db()
    seed_synthetic_patients()
    ensure_sample_documents()


bootstrap()
cfg = get_config()


def _parse_csv(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def _format_patient_label(p: dict) -> str:
    return f"{p['full_name']} ({p['patient_uid']}) — {p['gender']}, DOB {p['date_of_birth']}"


# --- Sidebar Navigation & AI Settings ---
with st.sidebar:
    st.markdown("### 🏥 MediKiosk")
    st.caption("Project ID: **SIH26047** • Hospital Intake Prototype")
    st.divider()

    page = st.radio(
        "Navigation",
        [
            "1. Clinical Dashboard",
            "2. Patient Registration & Intake",
            "3. Document Upload & OCR",
            "4. AI Summary & Doctor Review",
            "5. Patient Records & History",
        ],
    )

    st.divider()
    st.markdown("#### AI Engine Configuration")
    if cfg.gemini_api_key:
        st.success("Gemini API Key configured via environment/secrets.", icon="🔑")
    gemini_key_input = st.text_input(
        "Override Gemini API Key (optional)",
        value="",
        type="password",
        placeholder="Paste key only if overriding server secret",
        help="Uses Streamlit Secrets / .env automatically when configured, or falls back offline.",
    )
    force_offline = st.toggle(
        "Force Offline Fallback Mode",
        value=False,
        help="Demonstrates deterministic rule-based summarization without cloud calls.",
    )
    ocr_backend_label = "Tesseract OCR" if resolve_tesseract_cmd() else "RapidOCR (ONNX)"
    st.caption(f"OCR Engine: **{ocr_backend_label}** + **PyMuPDF**")
    st.warning(
        "Synthetic demo data only. Never upload real patient information to external cloud AI.",
        icon="⚠️",
    )


# --- Header Banner ---
st.markdown(
    """
    <div class="mk-banner">
        <h1>MediKiosk — AI-Assisted Patient Intake &amp; Medical Record Summarization</h1>
        <p>End-to-End Prototype: Registration &rarr; Symptom Intake &rarr; OCR Digitization &rarr; Gemini / Offline AI Summary &rarr; Doctor Approval &rarr; PDF Export</p>
    </div>
    """,
    unsafe_allow_html=True,
)


# ==============================================================================
# PAGE 1: CLINICAL DASHBOARD
# ==============================================================================
if page == "1. Clinical Dashboard":
    metrics = get_dashboard_metrics()
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Registered Patients", metrics["patients"])
    c2.metric("Intake Visits", metrics["intakes"])
    c3.metric("OCR Documents", metrics["documents"])
    c4.metric("Verified OCR Docs", metrics["verified_docs"])
    c5.metric("Approved Summaries", metrics["approved_summaries"])

    st.divider()
    left, right = st.columns([1.4, 1])

    with left:
        st.subheader("Registered Patients Queue")
        query = st.text_input("Search by Patient UID, Name, or Phone", placeholder="e.g. MK-2026-100101 or Aarav")
        patients = list_patients(search=query)
        if not patients:
            st.info("No matching patient records found.")
        else:
            for p in patients:
                intakes = list_intake_records(p["id"])
                latest_intake = intakes[0] if intakes else None
                summaries = list_clinical_summaries(p["id"])
                latest_sum = summaries[0] if summaries else None
                badge = (
                    "<span class='mk-pill mk-pill-green'>Summary Approved</span>"
                    if latest_sum and latest_sum["status"] == "approved"
                    else "<span class='mk-pill mk-pill-amber'>Pending Clinical Review</span>"
                )
                complaint = latest_intake["chief_complaint"] if latest_intake else "No intake submitted yet"
                st.markdown(
                    f"""
                    <div class="mk-card">
                        <div style="display:flex;justify-content:space-between;align-items:center;">
                            <div><strong>{p['full_name']}</strong> &nbsp;<code>{p['patient_uid']}</code></div>
                            <div>{badge}</div>
                        </div>
                        <div style="font-size:0.84rem;color:#475569;margin-top:4px;">
                            {p['gender']} &bull; DOB: {p['date_of_birth']} &bull; Blood: {p['blood_group'] or 'N/A'} &bull; {p['phone']}
                        </div>
                        <div style="font-size:0.86rem;color:#0F172A;margin-top:6px;">
                            <strong>Chief Complaint:</strong> {complaint}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with right:
        st.subheader("Synthetic Sample Medical Documents")
        st.caption("Download or test these pre-generated synthetic records in the OCR module:")
        sample_files = ensure_sample_documents()
        for sfile in sample_files:
            with st.container(border=True):
                st.markdown(f"**{sfile.name}**")
                st.download_button(
                    label=f"Download {sfile.suffix.upper()} Sample",
                    data=sfile.read_bytes(),
                    file_name=sfile.name,
                    key=f"dl_sample_{sfile.name}",
                    use_container_width=True,
                )


# ==============================================================================
# PAGE 2: PATIENT REGISTRATION & INTAKE
# ==============================================================================
elif page == "2. Patient Registration & Intake":
    tab_reg, tab_intake = st.tabs(["New Patient Registration", "Symptoms & Medical History Intake"])

    with tab_reg:
        st.subheader("Register New Patient")
        with st.form("register_patient_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            full_name = col1.text_input("Full Name *")
            dob = col2.date_input("Date of Birth *", value=date(1990, 1, 1), min_value=date(1900, 1, 1), max_value=date.today())
            gender = col1.selectbox("Gender *", ["Female", "Male", "Other"])
            phone = col2.text_input("Phone Number *", placeholder="+91-98XXXXXXXX")
            blood_group = col1.selectbox("Blood Group", ["O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-", "Unknown"])
            email = col2.text_input("Email (optional)")
            address = st.text_input("Address")
            em_col1, em_col2 = st.columns(2)
            em_name = em_col1.text_input("Emergency Contact Name")
            em_phone = em_col2.text_input("Emergency Contact Phone")

            submitted = st.form_submit_button("Register Patient & Generate UID", type="primary")
            if submitted:
                if len(full_name.strip()) < 2 or len(phone.strip()) < 7:
                    st.error("Please enter a valid full name and phone number.")
                else:
                    created = create_patient(
                        full_name=full_name,
                        date_of_birth=dob.isoformat(),
                        gender=gender,
                        phone=phone,
                        email=email,
                        blood_group=blood_group,
                        address=address,
                        emergency_contact_name=em_name,
                        emergency_contact_phone=em_phone,
                    )
                    st.session_state["active_patient_id"] = created["id"]
                    st.success(f"Patient registered! Assigned Unique ID: **{created['patient_uid']}**")

    with tab_intake:
        st.subheader("Patient Symptoms, Allergies, Medications & Vitals")
        patients = list_patients()
        if not patients:
            st.warning("Register a patient first.")
        else:
            default_idx = 0
            if "active_patient_id" in st.session_state:
                for idx, p in enumerate(patients):
                    if p["id"] == st.session_state["active_patient_id"]:
                        default_idx = idx
                        break

            selected_patient = st.selectbox(
                "Select Patient",
                patients,
                index=default_idx,
                format_func=_format_patient_label,
                key="intake_patient_select",
            )
            st.session_state["active_patient_id"] = selected_patient["id"]

            with st.form("intake_form"):
                c1, c2 = st.columns(2)
                visit_type = c1.selectbox("Visit Type", ["outpatient", "follow_up", "emergency", "diagnostic"])
                triage = c2.selectbox("Triage Priority", ["routine", "urgent", "emergency"])
                chief_complaint = st.text_area("Chief Complaint *", placeholder="Primary symptoms and duration...")
                symptoms_csv = st.text_input("Reported Symptoms (comma-separated)", placeholder="Fever, Dry cough, Fatigue")
                c3, c4 = st.columns(2)
                conditions_csv = c3.text_input("Existing Medical Conditions (comma-separated)", placeholder="Type 2 Diabetes, Hypertension")
                allergies_csv = c4.text_input("Known Allergies (comma-separated)", placeholder="Penicillin, Sulfa drugs")
                meds_csv = st.text_input("Current Medications (comma-separated)", placeholder="Metformin 500 mg BD, Amlodipine 5 mg OD")
                medical_history = st.text_area("Past Medical History", placeholder="Previous diagnoses, surgeries, hospitalizations...")
                prev_treatments = st.text_area("Previous Treatments / Therapies")

                st.markdown("**Vitals**")
                v1, v2, v3, v4 = st.columns(4)
                temp_c = v1.number_input("Temp (°C)", min_value=30.0, max_value=45.0, value=37.0, step=0.1)
                bp = v2.text_input("Blood Pressure", value="120/80")
                hr = v3.number_input("Heart Rate (bpm)", min_value=20, max_value=240, value=78)
                spo2 = v4.number_input("SpO2 (%)", min_value=50, max_value=100, value=98)

                save_intake = st.form_submit_button("Save Intake Record", type="primary")
                if save_intake:
                    if len(chief_complaint.strip()) < 3:
                        st.error("Chief complaint is required.")
                    else:
                        rec = create_intake_record(
                            patient_id=selected_patient["id"],
                            visit_type=visit_type,
                            triage_priority=triage,
                            chief_complaint=chief_complaint,
                            symptoms=_parse_csv(symptoms_csv),
                            medical_history=medical_history,
                            existing_conditions=_parse_csv(conditions_csv),
                            known_allergies=_parse_csv(allergies_csv),
                            current_medications=_parse_csv(meds_csv),
                            previous_treatments=prev_treatments,
                            vitals={
                                "temperature_c": temp_c,
                                "blood_pressure": bp.strip(),
                                "heart_rate_bpm": int(hr),
                                "spo2_percent": int(spo2),
                            },
                        )
                        st.success(f"Intake record #{rec['id']} saved for {selected_patient['full_name']}.")


# ==============================================================================
# PAGE 3: MEDICAL DOCUMENT UPLOAD & OCR
# ==============================================================================
elif page == "3. Document Upload & OCR":
    st.subheader("Upload Medical Reports & Run OCR Text Extraction")
    patients = list_patients()
    if not patients:
        st.warning("No patients registered yet.")
    else:
        selected_patient = st.selectbox(
            "Select Patient",
            patients,
            format_func=_format_patient_label,
            key="ocr_patient_select",
        )
        intakes = list_intake_records(selected_patient["id"])
        latest_intake_id = intakes[0]["id"] if intakes else None

        col_up, col_sample = st.columns([1.4, 1])
        with col_up:
            doc_type = st.selectbox(
                "Document Type",
                ["lab_report", "prescription", "discharge_summary", "imaging_report", "other"],
            )
            uploaded_file = st.file_uploader(
                "Upload Medical Document (PDF, JPG, JPEG, PNG — max 10 MB)",
                type=["pdf", "jpg", "jpeg", "png"],
            )
            if uploaded_file is not None and st.button("Process & Extract OCR Text", type="primary"):
                try:
                    with st.spinner("Validating file and running OCR extraction..."):
                        stored = validate_and_store_file(uploaded_file.name, uploaded_file.getvalue())
                        ocr_out = extract_text_from_document(stored.storage_path, stored.mime_type)
                        save_medical_document(
                            patient_id=selected_patient["id"],
                            intake_record_id=latest_intake_id,
                            original_filename=stored.original_filename,
                            stored_filename=stored.stored_filename,
                            storage_path=stored.storage_path,
                            mime_type=stored.mime_type,
                            file_size_bytes=stored.file_size_bytes,
                            sha256_hash=stored.sha256_hash,
                            document_type=doc_type,
                            engine_used=ocr_out.engine_used,
                            raw_ocr_text=ocr_out.raw_text,
                            confidence_score=ocr_out.confidence_score,
                            page_count=ocr_out.page_count,
                        )
                    st.success(
                        f"Extracted text from **{stored.original_filename}** using `{ocr_out.engine_used}` "
                        f"(Confidence: {ocr_out.confidence_score or 'N/A'}%)."
                    )
                except Exception as exc:
                    st.error(f"OCR Processing Error: {exc}")

        with col_sample:
            st.markdown("**Quick Demo: Load Synthetic Sample Report**")
            sample_files = ensure_sample_documents()
            sample_choice = st.selectbox("Choose Sample Document", sample_files, format_func=lambda p: p.name)
            if st.button("Import & OCR Sample Document"):
                try:
                    with st.spinner("Running real OCR on sample document..."):
                        stored = validate_and_store_file(sample_choice.name, sample_choice.read_bytes())
                        ocr_out = extract_text_from_document(stored.storage_path, stored.mime_type)
                        inferred_type = (
                            "lab_report"
                            if "lab" in sample_choice.name
                            else "prescription"
                            if "prescription" in sample_choice.name
                            else "discharge_summary"
                        )
                        save_medical_document(
                            patient_id=selected_patient["id"],
                            intake_record_id=latest_intake_id,
                            original_filename=stored.original_filename,
                            stored_filename=stored.stored_filename,
                            storage_path=stored.storage_path,
                            mime_type=stored.mime_type,
                            file_size_bytes=stored.file_size_bytes,
                            sha256_hash=stored.sha256_hash,
                            document_type=inferred_type,
                            engine_used=ocr_out.engine_used,
                            raw_ocr_text=ocr_out.raw_text,
                            confidence_score=ocr_out.confidence_score,
                            page_count=ocr_out.page_count,
                        )
                    st.success(f"Sample '{sample_choice.name}' processed via `{ocr_out.engine_used}`!")
                except Exception as exc:
                    st.error(f"Sample OCR failed: {exc}")

        st.divider()
        st.subheader("Extracted Documents & OCR Verification")
        docs = list_medical_documents(selected_patient["id"])
        if not docs:
            st.info("No medical documents uploaded for this patient yet.")
        else:
            for d in docs:
                status_label = "✅ Verified" if d["is_verified"] else "⏳ Needs Verification"
                with st.expander(
                    f"{d['original_filename']} ({d['document_type']}) — {status_label} | Engine: {d['engine_used']}",
                    expanded=not bool(d["is_verified"]),
                ):
                    st.caption(
                        f"Pages: {d['page_count']} • Size: {d['file_size_bytes']/1024:.1f} KB • "
                        f"Confidence: {d['confidence_score'] or 'N/A'}%"
                    )
                    if d["mime_type"].startswith("image/") and Path(d["storage_path"]).exists():
                        st.image(d["storage_path"], caption=d["original_filename"], width=500)

                    current_text = d["verified_ocr_text"] or d["raw_ocr_text"]
                    edited_text = st.text_area(
                        "Review & Correct Extracted Text",
                        value=current_text,
                        height=200,
                        key=f"ocr_edit_{d['id']}",
                    )
                    if st.button("Confirm & Verify Extracted Text", key=f"verify_btn_{d['id']}"):
                        update_verified_ocr(d["id"], edited_text)
                        st.success("OCR text verified and persisted.")
                        st.rerun()


# ==============================================================================
# PAGE 4: AI SUMMARY & DOCTOR REVIEW
# ==============================================================================
elif page == "4. AI Summary & Doctor Review":
    st.subheader("AI-Assisted Clinical Summary & Doctor Sign-Off")
    patients = list_patients()
    if not patients:
        st.warning("No patients registered yet.")
    else:
        selected_patient = st.selectbox(
            "Select Patient for Clinical Review",
            patients,
            format_func=_format_patient_label,
            key="summary_patient_select",
        )
        intakes = list_intake_records(selected_patient["id"])
        docs = list_medical_documents(selected_patient["id"])
        latest_intake = intakes[0] if intakes else None

        col_info, col_act = st.columns([2, 1])
        with col_info:
            st.write(
                f"**Available Sources:** {len(intakes)} intake record(s), {len(docs)} uploaded document(s) "
                f"({sum(1 for d in docs if d['is_verified'])} OCR-verified)"
            )
        with col_act:
            if st.button("Generate AI Medical Summary", type="primary", use_container_width=True):
                if not latest_intake and not docs:
                    st.error("Add an intake record or upload at least one document before summarizing.")
                else:
                    with st.spinner("Generating structured clinical summary..."):
                        outcome = summarize_patient_record(
                            patient=selected_patient,
                            intake=latest_intake,
                            documents=docs,
                            api_key_override=gemini_key_input,
                            force_offline=force_offline,
                        )
                        saved = save_clinical_summary(
                            patient_id=selected_patient["id"],
                            intake_record_id=latest_intake["id"] if latest_intake else None,
                            generation_mode=outcome.generation_mode,
                            model_name=outcome.model_name,
                            structured_summary=outcome.structured_summary,
                        )
                    if outcome.generation_mode == "gemini_api":
                        st.success(f"Generated structured summary #{saved['id']} via Gemini ({outcome.model_name}).")
                    else:
                        st.info(
                            f"Generated summary #{saved['id']} via **Offline Fallback** ({outcome.fallback_reason})."
                        )
                    st.rerun()

        st.divider()
        summaries = list_clinical_summaries(selected_patient["id"])
        if not summaries:
            st.info("No summaries generated yet. Click 'Generate AI Medical Summary' above.")
        else:
            latest_summary = summaries[0]
            mode_badge = (
                "Gemini Free API"
                if latest_summary["generation_mode"] == "gemini_api"
                else "Offline Fallback Extractor"
            )
            status_badge = "✅ Doctor Approved" if latest_summary["status"] == "approved" else "📝 Pending Doctor Review"
            st.markdown(f"**Summary #{latest_summary['id']}** • `{mode_badge}` • {status_badge}")

            s = latest_summary["structured_summary"]
            st.markdown("#### Doctor Review & Structured Editing")
            with st.form(f"doctor_review_form_{latest_summary['id']}"):
                c1, c2 = st.columns(2)
                overview = c1.text_area("1. Patient Overview", value=s.get("patient_overview", ""), height=110)
                history = c2.text_area("2. Medical History", value=s.get("medical_history", ""), height=110)

                c3, c4 = st.columns(2)
                symptoms_txt = c3.text_area(
                    "3. Reported Symptoms (one per line)",
                    value="\n".join(s.get("reported_symptoms", [])),
                    height=100,
                )
                conditions_txt = c4.text_area(
                    "4. Existing Medical Conditions (one per line)",
                    value="\n".join(s.get("existing_medical_conditions", [])),
                    height=100,
                )

                c5, c6 = st.columns(2)
                meds_txt = c5.text_area(
                    "5. Current Medications (one per line)",
                    value="\n".join(s.get("current_medications", [])),
                    height=100,
                )
                allergies_txt = c6.text_area(
                    "6. Known Allergies (one per line)",
                    value="\n".join(s.get("known_allergies", [])),
                    height=100,
                )

                c7, c8 = st.columns(2)
                labs_txt = c7.text_area(
                    "7. Important Laboratory Findings (one per line)",
                    value="\n".join(s.get("important_laboratory_findings", [])),
                    height=110,
                )
                treatments_txt = c8.text_area(
                    "8. Previous Treatments (one per line)",
                    value="\n".join(s.get("previous_treatments", [])),
                    height=110,
                )

                c9, c10 = st.columns(2)
                obs_txt = c9.text_area(
                    "9. Relevant Clinical Observations (one per line)",
                    value="\n".join(s.get("relevant_clinical_observations", [])),
                    height=110,
                )
                uncertain_txt = c10.text_area(
                    "10. Missing or Uncertain Information (one per line)",
                    value="\n".join(s.get("missing_or_uncertain_information", [])),
                    height=110,
                )

                doctor_notes = st.text_area(
                    "Attending Doctor Clinical Notes",
                    value=latest_summary.get("doctor_notes") or "",
                    placeholder="Physician verification notes and follow-up plan...",
                )
                dcol1, dcol2 = st.columns(2)
                doc_name = dcol1.text_input(
                    "Approving Doctor Name *",
                    value=latest_summary.get("approved_by_doctor") or "Dr. Ananya Sharma",
                )
                doc_reg = dcol2.text_input(
                    "Medical Registration No. *",
                    value=latest_summary.get("doctor_registration_no") or "MCI-2018-44912",
                )

                approve_clicked = st.form_submit_button("Verify & Approve Summary", type="primary")
                if approve_clicked:
                    lines = lambda txt: [ln.strip() for ln in txt.splitlines() if ln.strip()]
                    edited = {
                        "patient_overview": overview.strip(),
                        "medical_history": history.strip(),
                        "reported_symptoms": lines(symptoms_txt),
                        "existing_medical_conditions": lines(conditions_txt),
                        "current_medications": lines(meds_txt),
                        "known_allergies": lines(allergies_txt),
                        "important_laboratory_findings": lines(labs_txt),
                        "previous_treatments": lines(treatments_txt),
                        "relevant_clinical_observations": lines(obs_txt),
                        "missing_or_uncertain_information": lines(uncertain_txt),
                        "extracted_facts_citations": s.get("extracted_facts_citations", []),
                        "clinical_disclaimer": s.get("clinical_disclaimer", ""),
                    }
                    approve_clinical_summary(
                        summary_id=latest_summary["id"],
                        edited_summary=edited,
                        doctor_notes=doctor_notes,
                        doctor_name=doc_name,
                        doctor_registration_no=doc_reg,
                    )
                    st.success("Clinical summary verified and approved by physician!")
                    st.rerun()

            if latest_summary["status"] == "approved":
                pdf_bytes = generate_summary_pdf_bytes(
                    patient=selected_patient,
                    summary_record=latest_summary,
                )
                st.download_button(
                    label="📄 Download Approved Clinical Summary PDF",
                    data=pdf_bytes,
                    file_name=f"MediKiosk_{selected_patient['patient_uid']}_Summary.pdf",
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                )
            else:
                st.caption("Approve the summary above to unlock official PDF export.")


# ==============================================================================
# PAGE 5: PATIENT RECORDS & HISTORY
# ==============================================================================
elif page == "5. Patient Records & History":
    st.subheader("Persistent SQLite Patient Records Archive")
    patients = list_patients()
    if not patients:
        st.info("No records stored yet.")
    else:
        selected_patient = st.selectbox(
            "Select Patient Record",
            patients,
            format_func=_format_patient_label,
            key="history_patient_select",
        )
        st.json(
            {
                "patient_uid": selected_patient["patient_uid"],
                "full_name": selected_patient["full_name"],
                "dob": selected_patient["date_of_birth"],
                "gender": selected_patient["gender"],
                "blood_group": selected_patient["blood_group"],
                "phone": selected_patient["phone"],
                "address": selected_patient["address"],
            }
        )

        st.markdown("#### Intake Records")
        for rec in list_intake_records(selected_patient["id"]):
            with st.expander(f"Intake #{rec['id']} • {rec['visit_type']} ({rec['triage_priority']}) — {rec['created_at']}"):
                st.write(f"**Chief Complaint:** {rec['chief_complaint']}")
                st.write(f"**Symptoms:** {', '.join(rec['symptoms']) or 'None'}")
                st.write(f"**Conditions:** {', '.join(rec['existing_conditions']) or 'None'}")
                st.write(f"**Allergies:** {', '.join(rec['known_allergies']) or 'None'}")
                st.write(f"**Medications:** {', '.join(rec['current_medications']) or 'None'}")
                st.write(f"**Vitals:** `{json.dumps(rec['vitals'])}`")

        st.markdown("#### Uploaded Medical Documents")
        for doc in list_medical_documents(selected_patient["id"]):
            with st.expander(f"{doc['original_filename']} • {doc['document_type']} ({doc['engine_used']})"):
                st.text(doc["verified_ocr_text"] or doc["raw_ocr_text"])

        st.markdown("#### Clinical Summaries")
        for sm in list_clinical_summaries(selected_patient["id"]):
            with st.expander(f"Summary #{sm['id']} • {sm['status']} • {sm['generation_mode']}"):
                st.json(sm["structured_summary"])
                if sm["status"] == "approved":
                    pdf_bytes = generate_summary_pdf_bytes(patient=selected_patient, summary_record=sm)
                    st.download_button(
                        label="Download PDF",
                        data=pdf_bytes,
                        file_name=f"MediKiosk_{selected_patient['patient_uid']}_Summary_{sm['id']}.pdf",
                        mime="application/pdf",
                        key=f"hist_pdf_{sm['id']}",
                    )
