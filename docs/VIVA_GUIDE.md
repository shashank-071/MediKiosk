# MediKiosk (SIH26047) — Presentation & Viva Explanation Guide

## 1. Problem Statement & Motivation
In busy outpatient departments (OPDs), patients arrive with paper prescriptions, lab reports, and discharge summaries. Manually entering histories and scanning documents slows triage and increases transcription errors. **MediKiosk** streamlines patient intake by combining structured symptom registration, automated OCR digitization, and physician-verified AI summarization.

## 2. Architecture Walkthrough (Beginner-Friendly)
MediKiosk follows a clean 4-layer modular Python architecture:
- **Presentation Layer (`app.py` — Streamlit)**: Multi-page clinical UI for registration, intake, OCR verification, doctor review, and PDF export.
- **Document & OCR Engine (`src/ocr_engine.py`)**:
  - **Digital PDFs**: Uses `PyMuPDF` to read embedded selectable text directly with ~99.5% accuracy.
  - **Scanned PDFs & Images (JPG/PNG)**: Uses `OpenCV` + `Pillow` (EXIF orientation fix, upscaling, denoising, CLAHE contrast enhancement) followed by `RapidOCR` (or `Tesseract OCR` if installed) to extract text and compute confidence scores.
- **AI Summarizer & Safety Layer (`src/ai_summarizer.py`)**:
  - **Primary Mode**: Calls **Google Gemini Free API** (`gemini-2.5-flash`) with strict JSON schema output and anti-hallucination / anti-prompt-injection rules (`<untrusted_ocr>` tags).
  - **Offline Fallback Mode**: Automatically extracts labs, medications, allergies, and observations using deterministic regex/NLP rules whenever no API key is configured or internet is unavailable.
- **Persistence & Export Layer (`src/database.py`, `src/pdf_exporter.py`)**:
  - Stores patients, intake records, OCR text, and approved summaries in **SQLite** (`data/medikiosk.db`).
  - Exports doctor-approved clinical summaries as formatted PDFs via **ReportLab**.

## 3. Key Viva Questions & Answers
- **Q: How do you prevent the AI from hallucinating or diagnosing patients?**
  - *A:* The Gemini system prompt strictly forbids autonomous diagnosis or treatment recommendations, restricts output to 10 structured factual fields, requires explicit listing of `missing_or_uncertain_information`, and enforces manual doctor verification and approval before PDF export.
- **Q: What happens if the internet or Gemini API goes down during a hospital shift?**
  - *A:* MediKiosk automatically falls back to `generate_offline_fallback_summary()`, which extracts vitals, allergies, medications, and lab values deterministically from the intake record and OCR text and clearly labels the summary as `offline_fallback`.
- **Q: How does OCR handle both digital PDFs and photographed prescriptions?**
  - *A:* Each PDF page is checked for selectable text first (`PyMuPDF`). Digital pages are extracted directly; scanned pages and uploaded images are preprocessed with OpenCV (CLAHE contrast + denoising) and processed by RapidOCR/Tesseract, followed by a human-in-the-loop verification screen.
