"""Downloadable hospital-grade PDF summary generator using ReportLab."""

import html
import io
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


SECTION_LABELS: list[tuple[str, str]] = [
    ("patient_overview", "1. Patient Overview"),
    ("medical_history", "2. Medical History"),
    ("reported_symptoms", "3. Reported Symptoms"),
    ("existing_medical_conditions", "4. Existing Medical Conditions"),
    ("current_medications", "5. Current Medications"),
    ("known_allergies", "6. Known Allergies"),
    ("important_laboratory_findings", "7. Important Laboratory Findings"),
    ("previous_treatments", "8. Previous Treatments"),
    ("relevant_clinical_observations", "9. Relevant Clinical Observations"),
    ("missing_or_uncertain_information", "10. Missing or Uncertain Information"),
    ("extracted_facts_citations", "Source Citations"),
]


def _safe(val: Any) -> str:
    return html.escape(str(val or "")).replace("\n", "<br/>")


def generate_summary_pdf_bytes(
    *,
    patient: dict[str, Any],
    summary_record: dict[str, Any],
) -> bytes:
    """Render a clinical summary (approved or reviewed) as a formatted PDF byte stream."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"MediKiosk Summary - {patient.get('patient_uid', '')}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "MediTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#0F4C5C"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "MediSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "MediSection",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=colors.HexColor("#0F4C5C"),
        spaceBefore=8,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "MediBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1E293B"),
    )
    disclaimer_style = ParagraphStyle(
        "MediDisclaimer",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#7C2D12"),
        backColor=colors.HexColor("#FEF3C7"),
        borderPadding=6,
    )

    structured = summary_record.get("structured_summary") or {}
    approved_by = summary_record.get("approved_by_doctor") or "Pending Physician Approval"
    reg_no = summary_record.get("doctor_registration_no") or "N/A"
    approved_at = summary_record.get("approved_at") or "Not yet finalized"

    story = [
        Paragraph("MediKiosk — Clinical Intake &amp; Medical Summary", title_style),
        Paragraph(
            f"Project SIH26047 | Mode: {_safe(summary_record.get('generation_mode'))} "
            f"({_safe(summary_record.get('model_name'))}) | Status: {_safe(summary_record.get('status'))}",
            subtitle_style,
        ),
    ]

    meta_rows = [
        ["Patient UID", _safe(patient.get("patient_uid")), "Patient Name", _safe(patient.get("full_name"))],
        [
            "DOB / Gender",
            f"{_safe(patient.get('date_of_birth'))} ({_safe(patient.get('gender'))})",
            "Blood Group / Phone",
            f"{_safe(patient.get('blood_group') or 'N/A')} | {_safe(patient.get('phone'))}",
        ],
        [
            "Reviewing Doctor",
            _safe(approved_by),
            "Reg. No. / Approved",
            f"{_safe(reg_no)} | {_safe(approved_at)}",
        ],
    ]
    table = Table(meta_rows, colWidths=[33 * mm, 54 * mm, 35 * mm, 52 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 8))

    for key, label in SECTION_LABELS:
        val = structured.get(key)
        story.append(Paragraph(label, section_style))
        if isinstance(val, list):
            if not val:
                story.append(Paragraph("<i>None documented.</i>", body_style))
            else:
                for item in val:
                    story.append(Paragraph(f"&bull; {_safe(item)}", body_style))
        else:
            story.append(Paragraph(_safe(val or "Not documented."), body_style))

    doctor_notes = summary_record.get("doctor_notes")
    if doctor_notes:
        story.append(Paragraph("Attending Physician Notes", section_style))
        story.append(Paragraph(_safe(doctor_notes), body_style))

    story.append(Spacer(1, 10))
    disclaimer = structured.get("clinical_disclaimer") or (
        "AI-assisted summary verified by attending physician. Not a standalone medical device."
    )
    story.append(Paragraph(f"<b>Clinical Notice:</b> {_safe(disclaimer)}", disclaimer_style))

    doc.build(story)
    return buffer.getvalue()
