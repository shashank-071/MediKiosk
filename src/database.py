"""SQLite persistent database layer and synthetic demonstration seed data."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import secrets
import sqlite3
from typing import Any

from src.config import get_config


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


@contextmanager
def get_connection(db_path: Path | None = None):
    path = db_path or get_config().db_path
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    """Create SQLite tables if they do not exist."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_uid TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                date_of_birth TEXT NOT NULL,
                gender TEXT NOT NULL,
                phone TEXT NOT NULL,
                email TEXT,
                blood_group TEXT,
                address TEXT,
                emergency_contact_name TEXT,
                emergency_contact_phone TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS intake_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
                visit_type TEXT NOT NULL DEFAULT 'outpatient',
                triage_priority TEXT NOT NULL DEFAULT 'routine',
                chief_complaint TEXT NOT NULL,
                symptoms_json TEXT NOT NULL DEFAULT '[]',
                medical_history TEXT,
                existing_conditions_json TEXT NOT NULL DEFAULT '[]',
                known_allergies_json TEXT NOT NULL DEFAULT '[]',
                current_medications_json TEXT NOT NULL DEFAULT '[]',
                previous_treatments TEXT,
                vitals_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS medical_documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
                intake_record_id INTEGER REFERENCES intake_records(id) ON DELETE SET NULL,
                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL UNIQUE,
                storage_path TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                file_size_bytes INTEGER NOT NULL,
                sha256_hash TEXT NOT NULL,
                document_type TEXT NOT NULL DEFAULT 'other',
                engine_used TEXT NOT NULL,
                raw_ocr_text TEXT NOT NULL DEFAULT '',
                verified_ocr_text TEXT,
                confidence_score REAL,
                page_count INTEGER NOT NULL DEFAULT 1,
                is_verified INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS clinical_summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
                intake_record_id INTEGER REFERENCES intake_records(id) ON DELETE SET NULL,
                generation_mode TEXT NOT NULL,
                model_name TEXT NOT NULL,
                structured_summary_json TEXT NOT NULL,
                doctor_notes TEXT,
                approved_by_doctor TEXT,
                doctor_registration_no TEXT,
                status TEXT NOT NULL DEFAULT 'pending_review',
                created_at TEXT NOT NULL,
                approved_at TEXT
            );
            """
        )


def generate_patient_uid(conn: sqlite3.Connection) -> str:
    year = datetime.now(timezone.utc).year
    for _ in range(20):
        suffix = f"{secrets.randbelow(900000) + 100000}"
        candidate = f"MK-{year}-{suffix}"
        row = conn.execute(
            "SELECT 1 FROM patients WHERE patient_uid = ?", (candidate,)
        ).fetchone()
        if not row:
            return candidate
    raise RuntimeError("Could not generate unique patient UID.")


def seed_synthetic_patients(db_path: Path | None = None) -> int:
    """Insert 3 synthetic demonstration patients if the database is currently empty."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM patients").fetchone()["c"]
        if count > 0:
            return 0

        demo_records = [
            {
                "patient": (
                    "MK-2026-100101",
                    "Aarav Verma",
                    "1978-05-14",
                    "Male",
                    "+91-98111-22334",
                    "aarav.verma.demo@example.org",
                    "O+",
                    "42 Maple Residency, Sector 14, Pune",
                    "Meera Verma",
                    "+91-98111-22335",
                    utcnow_iso(),
                ),
                "intake": (
                    "outpatient",
                    "routine",
                    "Persistent dry cough and mild evening fever for 6 days",
                    json.dumps(["Dry cough", "Low-grade fever", "Fatigue"]),
                    "Type 2 diabetes mellitus diagnosed in 2020; appendectomy in 2012.",
                    json.dumps(["Type 2 Diabetes Mellitus", "Mild Hypertension"]),
                    json.dumps(["Penicillin (skin rash)"]),
                    json.dumps(["Metformin 500 mg twice daily", "Amlodipine 5 mg once daily"]),
                    "Outpatient glycemic management and dietary counseling.",
                    json.dumps(
                        {
                            "temperature_c": 37.9,
                            "blood_pressure": "134/84",
                            "heart_rate_bpm": 86,
                            "spo2_percent": 97,
                        }
                    ),
                    utcnow_iso(),
                ),
            },
            {
                "patient": (
                    "MK-2026-100102",
                    "Priya Nair",
                    "1989-11-22",
                    "Female",
                    "+91-97654-32109",
                    "priya.nair.demo@example.org",
                    "A+",
                    "18 Lakeview Apartments, Kochi",
                    "Suresh Nair",
                    "+91-97654-32100",
                    utcnow_iso(),
                ),
                "intake": (
                    "follow_up",
                    "urgent",
                    "Intermittent palpitations and exertional breathlessness over 2 weeks",
                    json.dumps(["Palpitations", "Shortness of breath on exertion"]),
                    "Hypothyroidism on regular replacement therapy since 2021.",
                    json.dumps(["Hypothyroidism", "Iron Deficiency Anemia"]),
                    json.dumps(["No known drug allergies"]),
                    json.dumps(["Levothyroxine 50 mcg once daily morning"]),
                    "Oral iron supplementation completed 3 months ago.",
                    json.dumps(
                        {
                            "temperature_c": 36.7,
                            "blood_pressure": "116/74",
                            "heart_rate_bpm": 98,
                            "spo2_percent": 98,
                        }
                    ),
                    utcnow_iso(),
                ),
            },
            {
                "patient": (
                    "MK-2026-100103",
                    "Rajesh Kulkarni",
                    "1964-02-08",
                    "Male",
                    "+91-99001-77889",
                    "rajesh.kulkarni.demo@example.org",
                    "B+",
                    "709 Shanti Nagar, Nagpur",
                    "Sunita Kulkarni",
                    "+91-99001-77880",
                    utcnow_iso(),
                ),
                "intake": (
                    "follow_up",
                    "routine",
                    "Post-discharge follow-up after mild hypertensive episode",
                    json.dumps(["Occasional morning headache", "Mild dizziness"]),
                    "Coronary artery evaluation in 2024; knee osteoarthritis.",
                    json.dumps(["Hypertension", "Dyslipidemia"]),
                    json.dumps(["Sulfa drugs"]),
                    json.dumps(["Telmisartan 40 mg daily", "Atorvastatin 20 mg nightly"]),
                    "2-day inpatient observation for blood pressure stabilization.",
                    json.dumps(
                        {
                            "temperature_c": 36.8,
                            "blood_pressure": "142/88",
                            "heart_rate_bpm": 76,
                            "spo2_percent": 98,
                        }
                    ),
                    utcnow_iso(),
                ),
            },
        ]

        inserted = 0
        for entry in demo_records:
            cur = conn.execute(
                """
                INSERT INTO patients (
                    patient_uid, full_name, date_of_birth, gender, phone, email,
                    blood_group, address, emergency_contact_name, emergency_contact_phone, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                entry["patient"],
            )
            patient_id = cur.lastrowid
            conn.execute(
                """
                INSERT INTO intake_records (
                    patient_id, visit_type, triage_priority, chief_complaint, symptoms_json,
                    medical_history, existing_conditions_json, known_allergies_json,
                    current_medications_json, previous_treatments, vitals_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (patient_id, *entry["intake"]),
            )
            inserted += 1
        return inserted


# --- CRUD Helpers ---

def create_patient(
    *,
    full_name: str,
    date_of_birth: str,
    gender: str,
    phone: str,
    email: str = "",
    blood_group: str = "",
    address: str = "",
    emergency_contact_name: str = "",
    emergency_contact_phone: str = "",
    db_path: Path | None = None,
) -> dict[str, Any]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        uid = generate_patient_uid(conn)
        created = utcnow_iso()
        cur = conn.execute(
            """
            INSERT INTO patients (
                patient_uid, full_name, date_of_birth, gender, phone, email,
                blood_group, address, emergency_contact_name, emergency_contact_phone, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                uid,
                full_name.strip(),
                date_of_birth.strip(),
                gender.strip(),
                phone.strip(),
                email.strip(),
                blood_group.strip(),
                address.strip(),
                emergency_contact_name.strip(),
                emergency_contact_phone.strip(),
                created,
            ),
        )
        row = conn.execute("SELECT * FROM patients WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def list_patients(search: str = "", db_path: Path | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        if search.strip():
            term = f"%{search.strip()}%"
            rows = conn.execute(
                """
                SELECT * FROM patients
                WHERE patient_uid LIKE ? OR full_name LIKE ? OR phone LIKE ?
                ORDER BY id DESC
                """,
                (term, term, term),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM patients ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def get_patient(patient_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)).fetchone()
        return dict(row) if row else None


def create_intake_record(
    *,
    patient_id: int,
    visit_type: str,
    triage_priority: str,
    chief_complaint: str,
    symptoms: list[str],
    medical_history: str,
    existing_conditions: list[str],
    known_allergies: list[str],
    current_medications: list[str],
    previous_treatments: str,
    vitals: dict[str, Any],
    db_path: Path | None = None,
) -> dict[str, Any]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO intake_records (
                patient_id, visit_type, triage_priority, chief_complaint, symptoms_json,
                medical_history, existing_conditions_json, known_allergies_json,
                current_medications_json, previous_treatments, vitals_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient_id,
                visit_type,
                triage_priority,
                chief_complaint.strip(),
                json.dumps(symptoms),
                medical_history.strip(),
                json.dumps(existing_conditions),
                json.dumps(known_allergies),
                json.dumps(current_medications),
                previous_treatments.strip(),
                json.dumps(vitals),
                utcnow_iso(),
            ),
        )
        row = conn.execute("SELECT * FROM intake_records WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _deserialize_intake(dict(row))


def _deserialize_intake(row: dict[str, Any]) -> dict[str, Any]:
    row["symptoms"] = json.loads(row.get("symptoms_json") or "[]")
    row["existing_conditions"] = json.loads(row.get("existing_conditions_json") or "[]")
    row["known_allergies"] = json.loads(row.get("known_allergies_json") or "[]")
    row["current_medications"] = json.loads(row.get("current_medications_json") or "[]")
    row["vitals"] = json.loads(row.get("vitals_json") or "{}")
    return row


def list_intake_records(patient_id: int | None = None, db_path: Path | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        if patient_id is not None:
            rows = conn.execute(
                "SELECT * FROM intake_records WHERE patient_id = ? ORDER BY id DESC",
                (patient_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM intake_records ORDER BY id DESC").fetchall()
        return [_deserialize_intake(dict(r)) for r in rows]


def save_medical_document(
    *,
    patient_id: int,
    intake_record_id: int | None,
    original_filename: str,
    stored_filename: str,
    storage_path: str,
    mime_type: str,
    file_size_bytes: int,
    sha256_hash: str,
    document_type: str,
    engine_used: str,
    raw_ocr_text: str,
    confidence_score: float | None,
    page_count: int,
    db_path: Path | None = None,
) -> dict[str, Any]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO medical_documents (
                patient_id, intake_record_id, original_filename, stored_filename, storage_path,
                mime_type, file_size_bytes, sha256_hash, document_type, engine_used,
                raw_ocr_text, confidence_score, page_count, is_verified, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                patient_id,
                intake_record_id,
                original_filename,
                stored_filename,
                storage_path,
                mime_type,
                file_size_bytes,
                sha256_hash,
                document_type,
                engine_used,
                raw_ocr_text,
                confidence_score,
                page_count,
                utcnow_iso(),
            ),
        )
        row = conn.execute("SELECT * FROM medical_documents WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def list_medical_documents(patient_id: int | None = None, db_path: Path | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        if patient_id is not None:
            rows = conn.execute(
                "SELECT * FROM medical_documents WHERE patient_id = ? ORDER BY id DESC",
                (patient_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM medical_documents ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def update_verified_ocr(doc_id: int, verified_text: str, db_path: Path | None = None) -> dict[str, Any]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE medical_documents SET verified_ocr_text = ?, is_verified = 1 WHERE id = ?",
            (verified_text.strip(), doc_id),
        )
        row = conn.execute("SELECT * FROM medical_documents WHERE id = ?", (doc_id,)).fetchone()
        return dict(row)


def save_clinical_summary(
    *,
    patient_id: int,
    intake_record_id: int | None,
    generation_mode: str,
    model_name: str,
    structured_summary: dict[str, Any],
    db_path: Path | None = None,
) -> dict[str, Any]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO clinical_summaries (
                patient_id, intake_record_id, generation_mode, model_name,
                structured_summary_json, status, created_at
            ) VALUES (?, ?, ?, ?, ?, 'pending_review', ?)
            """,
            (
                patient_id,
                intake_record_id,
                generation_mode,
                model_name,
                json.dumps(structured_summary),
                utcnow_iso(),
            ),
        )
        row = conn.execute("SELECT * FROM clinical_summaries WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _deserialize_summary(dict(row))


def approve_clinical_summary(
    *,
    summary_id: int,
    edited_summary: dict[str, Any],
    doctor_notes: str,
    doctor_name: str,
    doctor_registration_no: str,
    db_path: Path | None = None,
) -> dict[str, Any]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE clinical_summaries
            SET structured_summary_json = ?, doctor_notes = ?, approved_by_doctor = ?,
                doctor_registration_no = ?, status = 'approved', approved_at = ?
            WHERE id = ?
            """,
            (
                json.dumps(edited_summary),
                doctor_notes.strip(),
                doctor_name.strip(),
                doctor_registration_no.strip(),
                utcnow_iso(),
                summary_id,
            ),
        )
        row = conn.execute("SELECT * FROM clinical_summaries WHERE id = ?", (summary_id,)).fetchone()
        return _deserialize_summary(dict(row))


def _deserialize_summary(row: dict[str, Any]) -> dict[str, Any]:
    row["structured_summary"] = json.loads(row.get("structured_summary_json") or "{}")
    return row


def list_clinical_summaries(patient_id: int | None = None, db_path: Path | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        if patient_id is not None:
            rows = conn.execute(
                "SELECT * FROM clinical_summaries WHERE patient_id = ? ORDER BY id DESC",
                (patient_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM clinical_summaries ORDER BY id DESC").fetchall()
        return [_deserialize_summary(dict(r)) for r in rows]


def get_dashboard_metrics(db_path: Path | None = None) -> dict[str, int]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        return {
            "patients": conn.execute("SELECT COUNT(*) AS c FROM patients").fetchone()["c"],
            "intakes": conn.execute("SELECT COUNT(*) AS c FROM intake_records").fetchone()["c"],
            "documents": conn.execute("SELECT COUNT(*) AS c FROM medical_documents").fetchone()["c"],
            "verified_docs": conn.execute(
                "SELECT COUNT(*) AS c FROM medical_documents WHERE is_verified = 1"
            ).fetchone()["c"],
            "summaries": conn.execute("SELECT COUNT(*) AS c FROM clinical_summaries").fetchone()["c"],
            "approved_summaries": conn.execute(
                "SELECT COUNT(*) AS c FROM clinical_summaries WHERE status = 'approved'"
            ).fetchone()["c"],
        }
