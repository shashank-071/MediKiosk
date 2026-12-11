"""Authentication, JWT lifecycle, and RBAC permission tests."""

from app.core.config import get_settings
from tests.conftest import auth_headers


def test_login_and_rbac_enforcement(test_env):
    client, _session_maker, _upload_dir = test_env
    settings = get_settings()

    # Unauthenticated access blocked
    assert client.get("/api/v1/patients").status_code == 401

    # Invalid password rejected
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": settings.DEMO_DOCTOR_EMAIL, "password": "WrongPassword123!"},
    )
    assert bad.status_code == 401

    # Staff can login and access /me
    staff_headers = auth_headers(client, settings.DEMO_STAFF_EMAIL, settings.DEMO_STAFF_PASSWORD)
    me_resp = client.get("/api/v1/auth/me", headers=staff_headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["role"] == "kiosk_staff"

    # Staff cannot access admin audit logs or stats
    assert client.get("/api/v1/admin/audit-logs", headers=staff_headers).status_code == 403
    assert client.get("/api/v1/admin/stats", headers=staff_headers).status_code == 403

    # Doctor cannot access admin endpoints
    doc_headers = auth_headers(client, settings.DEMO_DOCTOR_EMAIL, settings.DEMO_DOCTOR_PASSWORD)
    assert client.get("/api/v1/admin/users", headers=doc_headers).status_code == 403

    # Admin can access stats and audit logs (which includes the failed login above!)
    admin_headers = auth_headers(client, settings.DEMO_ADMIN_EMAIL, settings.DEMO_ADMIN_PASSWORD)
    logs_resp = client.get("/api/v1/admin/audit-logs", headers=admin_headers)
    assert logs_resp.status_code == 200
    actions = {item["action"] for item in logs_resp.json()["items"]}
    assert "auth.login_failed" in actions
    assert "auth.login" in actions


def test_token_refresh_flow(test_env):
    client, _sm, _up = test_env
    settings = get_settings()

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": settings.DEMO_DOCTOR_EMAIL, "password": settings.DEMO_DOCTOR_PASSWORD},
    )
    assert login_resp.status_code == 200
    refresh_token = login_resp.json()["refresh_token"]

    ref_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert ref_resp.status_code == 200
    new_access = ref_resp.json()["access_token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_access}"}).status_code == 200
