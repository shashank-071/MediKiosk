"""Patient registration, search, medical intake records, and soft-delete tests."""

from app.core.config import get_settings
from tests.conftest import auth_headers


def test_patient_registration_search_and_intake(test_env):
    client, _sm, _up = test_env
    settings = get_settings()
    staff_headers = auth_headers(client, settings.DEMO_STAFF_EMAIL, settings.DEMO_STAFF_PASSWORD)
    admin_headers = auth_headers(client, settings.DEMO_ADMIN_EMAIL, settings.DEMO_ADMIN_PASSWORD)

    # Register new patient
    create_resp = client.post(
        "/api/v1/patients",
        headers=staff_headers,
        json={
            "full_name": "Neha Deshpande",
            "date_of_birth": "1992-07-19",
            "gender": "female",
            "phone": "+91-98220-55667",
            "blood_group": "B+",
            "address": "12 Green Park, Pune",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    patient = create_resp.json()
    assert patient["patient_uid"].startswith("MK-")

    # Search by unique patient_uid
    search_resp = client.get(f"/api/v1/patients?q={patient['patient_uid']}", headers=staff_headers)
    assert search_resp.status_code == 200
    assert search_resp.json()["total"] == 1

    # Submit intake medical record
    rec_resp = client.post(
        "/api/v1/medical-records",
        headers=staff_headers,
        json={
            "patient_id": patient["id"],
            "visit_type": "outpatient",
            "chief_complaint": "Fever and sore throat for 3 days",
            "reported_symptoms": ["Fever", "Sore throat"],
            "existing_conditions": ["Seasonal Allergic Rhinitis"],
            "known_allergies": ["Aspirin"],
            "current_medications": ["Paracetamol 500mg SOS"],
            "vitals": {"temperature_c": 38.2, "spo2_percent": 99},
            "triage_priority": "routine",
        },
    )
    assert rec_resp.status_code == 201, rec_resp.text
    assert rec_resp.json()["status"] == "intake_submitted"

    # Invalid future DOB rejected
    bad_patient = client.post(
        "/api/v1/patients",
        headers=staff_headers,
        json={
            "full_name": "Future Person",
            "date_of_birth": "2099-01-01",
            "gender": "other",
            "phone": "1234567890",
        },
    )
    assert bad_patient.status_code == 422

    # Staff cannot delete patients; admin can soft-delete
    assert client.delete(f"/api/v1/patients/{patient['id']}", headers=staff_headers).status_code == 403
    del_resp = client.delete(f"/api/v1/patients/{patient['id']}", headers=admin_headers)
    assert del_resp.status_code == 200
    assert client.get(f"/api/v1/patients/{patient['id']}", headers=admin_headers).status_code == 404
