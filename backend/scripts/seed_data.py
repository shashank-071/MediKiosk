"""Idempotent database seeding script for roles, permissions, demo accounts, and synthetic patients."""

from datetime import date
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.permissions import DEFAULT_ROLE_PERMISSIONS, PERMISSION_DESCRIPTIONS, RoleName
from app.core.security import hash_password
from app.models.medical_record import MedicalRecord
from app.models.patient import Patient
from app.models.user import Doctor, Permission, Role, RolePermission, User


ROLE_DESCRIPTIONS = {
    RoleName.ADMIN: "Hospital system administrator with user, role, and audit log governance.",
    RoleName.DOCTOR: "Attending physician authorized to review OCR, generate/approve summaries, and export PDFs.",
    RoleName.KIOSK_STAFF: "Front-desk/kiosk staff authorized to register patients, submit intake, and verify OCR.",
}


def seed_rbac(db: Session) -> dict[str, Role]:
    """Create canonical permissions and roles if absent."""
    perms_by_code: dict[str, Permission] = {}
    for code, desc in PERMISSION_DESCRIPTIONS.items():
        perm = db.execute(select(Permission).where(Permission.code == code)).scalar_one_or_none()
        if not perm:
            perm = Permission(code=code, description=desc)
            db.add(perm)
            db.flush()
        perms_by_code[code] = perm

    roles_by_name: dict[str, Role] = {}
    for role_name, perm_codes in DEFAULT_ROLE_PERMISSIONS.items():
        role = db.execute(select(Role).where(Role.name == role_name)).scalar_one_or_none()
        if not role:
            role = Role(name=role_name, description=ROLE_DESCRIPTIONS.get(role_name, ""))
            db.add(role)
            db.flush()
            for code in perm_codes:
                db.add(RolePermission(role_id=role.id, permission_id=perms_by_code[code].id))
        roles_by_name[role_name] = role

    db.commit()
    return roles_by_name


def seed_demo_users_and_patients(db: Session) -> None:
    """Seed demo accounts and synthetic demonstration patients."""
    settings = get_settings()
    roles = seed_rbac(db)

    def ensure_user(email: str, full_name: str, password: str, role_name: str) -> User:
        user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if not user:
            user = User(
                email=email,
                full_name=full_name,
                password_hash=hash_password(password),
                role_id=roles[role_name].id,
                is_active=True,
            )
            db.add(user)
            db.flush()
        return user

    ensure_user(
        settings.DEMO_ADMIN_EMAIL,
        "Kavita Deshmukh (Hospital Admin)",
        settings.DEMO_ADMIN_PASSWORD,
        RoleName.ADMIN,
    )
    ensure_user(
        settings.DEMO_STAFF_EMAIL,
        "Rohan Mehta (Intake Kiosk Officer)",
        settings.DEMO_STAFF_PASSWORD,
        RoleName.KIOSK_STAFF,
    )

    doc_user_1 = ensure_user(
        settings.DEMO_DOCTOR_EMAIL,
        "Ananya Sharma",
        settings.DEMO_DOCTOR_PASSWORD,
        RoleName.DOCTOR,
    )
    doc_1 = db.execute(select(Doctor).where(Doctor.user_id == doc_user_1.id)).scalar_one_or_none()
    if not doc_1:
        doc_1 = Doctor(
            user_id=doc_user_1.id,
            registration_number="MCI-2018-44912",
            specialization="Internal Medicine",
            department="General Medicine",
            phone="+91-98200-11223",
            is_available=True,
        )
        db.add(doc_1)
        db.flush()

    doc_user_2 = ensure_user(
        "dr.iyer@medikiosk.local",
        "Vikram Iyer",
        settings.DEMO_DOCTOR_PASSWORD,
        RoleName.DOCTOR,
    )
    doc_2 = db.execute(select(Doctor).where(Doctor.user_id == doc_user_2.id)).scalar_one_or_none()
    if not doc_2:
        doc_2 = Doctor(
            user_id=doc_user_2.id,
            registration_number="MCI-2016-38105",
            specialization="Cardiology",
            department="Cardiology",
            phone="+91-98200-44556",
            is_available=True,
        )
        db.add(doc_2)
        db.flush()

    synthetic_patients = [
        {
            "patient_uid": "MK-2026-100101",
            "full_name": "Aarav Verma",
            "date_of_birth": date(1978, 5, 14),
            "gender": "male",
            "phone": "+91-98111-22334",
            "email": "aarav.verma.demo@example.org",
            "address": "42 Maple Residency, Sector 14, Pune",
            "blood_group": "O+",
            "emergency_contact_name": "Meera Verma",
            "emergency_contact_phone": "+91-98111-22335",
            "record": {
                "assigned_doctor_id": doc_1.id,
                "visit_type": "outpatient",
                "chief_complaint": "Persistent dry cough and mild evening fever for 6 days",
                "reported_symptoms": ["Dry cough", "Low-grade fever", "Fatigue"],
                "medical_history": "Type 2 diabetes mellitus diagnosed in 2020; appendectomy in 2012.",
                "existing_conditions": ["Type 2 Diabetes Mellitus", "Mild Hypertension"],
                "known_allergies": ["Penicillin (skin rash)"],
                "current_medications": ["Metformin 500 mg twice daily", "Amlodipine 5 mg once daily"],
                "previous_treatments": "Outpatient glycemic management and dietary counseling.",
                "vitals": {
                    "temperature_c": 37.9,
                    "blood_pressure": "134/84",
                    "heart_rate_bpm": 86,
                    "spo2_percent": 97,
                    "weight_kg": 76.5,
                    "height_cm": 173.0,
                },
                "triage_priority": "routine",
            },
        },
        {
            "patient_uid": "MK-2026-100102",
            "full_name": "Priya Nair",
            "date_of_birth": date(1989, 11, 22),
            "gender": "female",
            "phone": "+91-97654-32109",
            "email": "priya.nair.demo@example.org",
            "address": "18 Lakeview Apartments, Kochi",
            "blood_group": "A+",
            "emergency_contact_name": "Suresh Nair",
            "emergency_contact_phone": "+91-97654-32100",
            "record": {
                "assigned_doctor_id": doc_2.id,
                "visit_type": "follow_up",
                "chief_complaint": "Intermittent palpitations and exertional breathlessness over 2 weeks",
                "reported_symptoms": ["Palpitations", "Shortness of breath on exertion"],
                "medical_history": "Hypothyroidism on regular replacement therapy since 2021.",
                "existing_conditions": ["Hypothyroidism", "Iron Deficiency Anemia"],
                "known_allergies": ["No known drug allergies"],
                "current_medications": ["Levothyroxine 50 mcg once daily morning"],
                "previous_treatments": "Oral iron supplementation completed 3 months ago.",
                "vitals": {
                    "temperature_c": 36.7,
                    "blood_pressure": "116/74",
                    "heart_rate_bpm": 98,
                    "spo2_percent": 98,
                    "weight_kg": 58.0,
                    "height_cm": 161.0,
                },
                "triage_priority": "urgent",
            },
        },
        {
            "patient_uid": "MK-2026-100103",
            "full_name": "Rajesh Kulkarni",
            "date_of_birth": date(1964, 2, 8),
            "gender": "male",
            "phone": "+91-99001-77889",
            "email": "rajesh.kulkarni.demo@example.org",
            "address": "709 Shanti Nagar, Nagpur",
            "blood_group": "B+",
            "emergency_contact_name": "Sunita Kulkarni",
            "emergency_contact_phone": "+91-99001-77880",
            "record": {
                "assigned_doctor_id": doc_2.id,
                "visit_type": "follow_up",
                "chief_complaint": "Post-discharge follow-up after mild hypertensive episode",
                "reported_symptoms": ["Occasional morning headache", "Mild dizziness"],
                "medical_history": "Coronary artery evaluation in 2024; osteoarthritis knee.",
                "existing_conditions": ["Hypertension", "Dyslipidemia"],
                "known_allergies": ["Sulfa drugs"],
                "current_medications": ["Telmisartan 40 mg daily", "Atorvastatin 20 mg nightly"],
                "previous_treatments": "2-day inpatient observation for blood pressure stabilization.",
                "vitals": {
                    "temperature_c": 36.8,
                    "blood_pressure": "142/88",
                    "heart_rate_bpm": 76,
                    "spo2_percent": 98,
                    "weight_kg": 79.0,
                    "height_cm": 170.0,
                },
                "triage_priority": "routine",
            },
        },
    ]

    for p_data in synthetic_patients:
        existing = db.execute(
            select(Patient).where(Patient.patient_uid == p_data["patient_uid"])
        ).scalar_one_or_none()
        if not existing:
            rec_data = p_data.pop("record")
            patient = Patient(**p_data)
            db.add(patient)
            db.flush()
            db.add(MedicalRecord(patient_id=patient.id, **rec_data))

    db.commit()
    print("MediKiosk seed completed successfully.")


if __name__ == "__main__":
    with SessionLocal() as session:
        seed_demo_users_and_patients(session)
