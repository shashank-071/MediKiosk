"""Generate synthetic sample medical documents (digital PDF + scanned-style PNG) for demonstration."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from src.config import get_config


def create_digital_lab_report_pdf(dest: Path) -> None:
    c = canvas.Canvas(str(dest), pagesize=A4)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(50, 790, "CITY DIAGNOSTIC LABORATORY (SYNTHETIC SAMPLE)")
    c.setFont("Helvetica", 10)
    c.drawString(50, 770, "Patient: Aarav Verma  |  UID: MK-2026-100101  |  Age/Sex: 48Y / Male")
    c.drawString(50, 754, "Report Date: 2026-12-09  |  Ref. Physician: Dr. Ananya Sharma")
    c.line(50, 744, 540, 744)

    lines = [
        ("COMPLETE BLOOD COUNT & METABOLIC PANEL", True),
        ("Hemoglobin: 13.8 g/dL (Ref: 13.0 - 17.0) - Normal", False),
        ("WBC Count: 11,400 /uL (Ref: 4,000 - 11,000) - Mildly Elevated", False),
        ("Platelet Count: 245,000 /uL (Ref: 150,000 - 450,000) - Normal", False),
        ("Fasting Blood Glucose: 148 mg/dL (Ref: 70 - 99) - Elevated", False),
        ("HbA1c: 7.4 % (Ref: < 5.7 %) - Suboptimal Glycemic Control", False),
        ("Serum Creatinine: 0.95 mg/dL (Ref: 0.70 - 1.30) - Normal", False),
        ("CRP (C-Reactive Protein): 18.2 mg/L (Ref: < 5.0) - Elevated", False),
        ("Note: Synthetic laboratory record generated for MediKiosk demonstration.", False),
    ]
    y = 716
    for text, bold in lines:
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 11 if bold else 10)
        c.drawString(50, y, text)
        y -= 22
    c.save()


def create_scanned_prescription_png(dest: Path) -> None:
    img = Image.new("RGB", (1400, 920), color=(248, 250, 252))
    draw = ImageDraw.Draw(img)
    title_font = ImageFont.load_default(size=28)
    body_font = ImageFont.load_default(size=22)

    draw.rectangle([40, 40, 1360, 880], outline=(15, 76, 92), width=4)
    lines = [
        "SUNRISE COMMUNITY CLINIC - PRESCRIPTION (SYNTHETIC)",
        "Patient: Priya Nair  |  UID: MK-2026-100102  |  Date: 2026-12-08",
        "Known Allergies: None reported",
        "Vitals Recorded: BP 116/74 mmHg, HR 98 bpm, SpO2 98%",
        "Rx:",
        "1. Tab. Levothyroxine 50 mcg - 1 tablet daily before breakfast",
        "2. Cap. Ferrous Ascorbate 100 mg - 1 capsule after lunch (30 days)",
        "3. Advised: Thyroid profile (TSH, Free T4) and Ferritin panel review",
        "Signed: Dr. Vikram Iyer (Reg: MCI-2016-38105)",
    ]
    y = 85
    for idx, line in enumerate(lines):
        draw.text((80, y), line, fill=(15, 23, 42), font=title_font if idx == 0 else body_font)
        y += 84 if idx == 0 else 72
    img.save(dest, format="PNG")


def create_discharge_summary_pdf(dest: Path) -> None:
    c = canvas.Canvas(str(dest), pagesize=A4)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(50, 790, "METRO HEART INSTITUTE - DISCHARGE SUMMARY (SYNTHETIC)")
    c.setFont("Helvetica", 10)
    c.drawString(50, 770, "Patient: Rajesh Kulkarni  |  UID: MK-2026-100103  |  Admission: 2026-12-01 to 2026-12-03")
    c.line(50, 756, 540, 756)

    paragraphs = [
        "Reason for Admission: Elevated blood pressure (174/102 mmHg) with morning headache.",
        "Known Allergies: Sulfa drugs.",
        "Past History: Hypertension, Dyslipidemia, Knee Osteoarthritis.",
        "Hospital Course: Observed for 48 hours; antihypertensive regimen adjusted. BP stabilized to 136/84 mmHg.",
        "Key Investigations: ECG normal sinus rhythm; Troponin-I negative; Serum K+ 4.2 mEq/L; LDL 118 mg/dL.",
        "Discharge Medications: Telmisartan 40 mg OD, Atorvastatin 20 mg HS.",
        "Follow-up: Cardiology outpatient review in 1 week with home BP log.",
    ]
    y = 720
    for p in paragraphs:
        c.drawString(50, y, p)
        y -= 28
    c.save()


def ensure_sample_documents(sample_dir: Path | None = None) -> list[Path]:
    out = sample_dir or get_config().sample_dir
    out.mkdir(parents=True, exist_ok=True)
    files = [
        out / "sample_lab_report_aarav.pdf",
        out / "sample_prescription_priya.png",
        out / "sample_discharge_summary_rajesh.pdf",
    ]
    if not files[0].exists():
        create_digital_lab_report_pdf(files[0])
    if not files[1].exists():
        create_scanned_prescription_png(files[1])
    if not files[2].exists():
        create_discharge_summary_pdf(files[2])
    return files
