# MediKiosk — AI-Assisted Patient Intake & Medical Record Summarization (SIH26047)

A functional, end-to-end **Python + Streamlit** healthcare intake prototype built for the final-year B.Tech Computer Science major project (**SIH26047**).

> **Clinical Disclaimer:** MediKiosk is an academic workflow prototype using synthetic demonstration data. It is **not** a clinically validated medical device and never provides autonomous diagnoses or treatment recommendations. All summaries require review and approval by a licensed physician.

---

## Core Features Implemented

1. **Clinical Dashboard** — Live patient, intake, OCR document, and approved summary metrics, searchable patient queue, and downloadable synthetic sample reports.
2. **Patient Registration & Unique ID Generation** — Registers patients into persistent SQLite storage with collision-free `MK-YYYY-XXXXXX` IDs.
3. **Symptoms, Allergies, Medications & Vitals Intake** — Structured clinical intake form linked to each patient.
4. **Medical Document Upload (PDF, JPG, JPEG, PNG)** — Magic-byte and file-size validation with secure UUID storage.
5. **Hybrid OCR Text Extraction** — Direct digital text extraction from selectable PDFs via **PyMuPDF**, plus automatic OpenCV preprocessing + **RapidOCR (ONNX)** / **Tesseract OCR** for scanned PDFs and prescription/report images, with manual OCR text review & verification.
6. **AI-Assisted Summarization (Gemini Free API + Offline Fallback)** — Uses Google **Gemini Free API** (`gemini-2.5-flash`) with strict non-diagnostic structured JSON output, and automatically falls back to a deterministic rule-based clinical extractor when offline or when no API key is configured.
7. **Doctor Review, Editing & Approval** — Clinicians can edit every section of the generated 10-part summary, add physician notes, and record their name & registration number.
8. **Downloadable PDF Summary** — Generates a formatted hospital-grade PDF summary via **ReportLab**.
9. **SQLite Persistence & Synthetic Demo Data** — Pre-seeded with 3 realistic synthetic patients and 3 sample medical documents (`sample_documents/`).

---

## Project Structure

```text
MediKiosk/
├── app.py                      # Main Streamlit application
├── requirements.txt            # Minimal prototype dependencies
├── .env.example                # Environment variable template
├── .gitignore
├── README.md
├── src/
│   ├── config.py               # Environment configuration loader
│   ├── database.py             # SQLite schema, CRUD, and synthetic seeding
│   ├── ocr_engine.py           # PyMuPDF + OpenCV + RapidOCR / Tesseract OCR
│   ├── ai_summarizer.py        # Gemini Free API + deterministic offline fallback
│   ├── pdf_exporter.py         # ReportLab clinical PDF generator
│   └── sample_generator.py     # Synthetic sample PDF & PNG report generator
├── sample_documents/           # Pre-generated synthetic medical reports
├── tests/
│   └── test_prototype.py       # Automated pytest verification suite
└── docs/
    └── ARCHITECTURE.md         # System architecture, ER, and data flow diagrams
```

---

## Quick Start (Run Locally)

### 1. Create virtual environment & install dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Optional: Configure Gemini Free API Key

Copy `.env.example` to `.env` and add a free Google AI Studio key (`GEMINI_API_KEY=...`), **or** paste your key directly in the Streamlit sidebar at runtime.

If no API key is provided (or if there is no internet access), MediKiosk automatically uses its **Offline Fallback Summarizer**.

### 3. Launch MediKiosk

```powershell
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

### 4. Run Automated Tests

```powershell
pytest -v
```

---

## End-to-End Viva Demonstration Flow

1. Open **1. Clinical Dashboard** to inspect pre-seeded synthetic patients (`MK-2026-100101` Aarav Verma, `MK-2026-100102` Priya Nair, `MK-2026-100103` Rajesh Kulkarni) and download synthetic sample reports.
2. Go to **2. Patient Registration & Intake** to register a new patient (or pick an existing patient) and submit symptoms, allergies, medications, and vitals.
3. Go to **3. Document Upload & OCR**, upload a PDF/PNG (or click **Import & OCR Sample Document**), inspect the extracted OCR text and confidence score, and click **Confirm & Verify Extracted Text**.
4. Go to **4. AI Summary & Doctor Review**, click **Generate AI Medical Summary** (via Gemini Free API or Offline Fallback), review/edit any section, enter doctor details, click **Verify & Approve Summary**, and download the final PDF report.
5. Go to **5. Patient Records & History** (and restart the app if desired) to verify full SQLite persistence.
