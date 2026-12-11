"""Admin user management, role permissions, stats, and security header tests."""

from app.core.config import get_settings
from tests.conftest import auth_headers


def test_admin_user_creation_stats_and_security_headers(test_env):
    client, _sm, _up = test_env
    settings = get_settings()
    admin_headers = auth_headers(client, settings.DEMO_ADMIN_EMAIL, settings.DEMO_ADMIN_PASSWORD)

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "SAMEORIGIN"

    stats = client.get("/api/v1/admin/stats", headers=admin_headers)
    assert stats.status_code == 200
    assert stats.json()["total_patients"] >= 3
    assert stats.json()["active_doctors"] >= 2

    # Admin creates a new doctor user
    new_doc = client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "email": "dr.kapoor@medikiosk.local",
            "full_name": "Siddharth Kapoor",
            "password": "StrongPassword@2026",
            "role_name": "doctor",
            "registration_number": "MCI-2020-99100",
            "specialization": "Pulmonology",
            "department": "Respiratory Medicine",
        },
    )
    assert new_doc.status_code == 201, new_doc.text
    assert new_doc.json()["doctor_registration_number"] == "MCI-2020-99100"

    # New doctor can login
    doc_headers = auth_headers(client, "dr.kapoor@medikiosk.local", "StrongPassword@2026")
    assert client.get("/api/v1/patients", headers=doc_headers).status_code == 200
