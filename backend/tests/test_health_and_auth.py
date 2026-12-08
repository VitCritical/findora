from unittest.mock import MagicMock, patch

import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app

client = TestClient(app)


def test_health_check() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"


def test_auth_me_requires_token() -> None:
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_auth_me_promotes_allowlisted_admin() -> None:
    secret = "test-secret-key-at-least-32-bytes-long"
    token = jwt.encode(
        {"sub": "user-123", "email": "admin@campus.edu"},
        secret,
        algorithm="HS256",
    )

    mock_settings = Settings(
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="service-role",
        supabase_jwt_secret=secret,
        admin_email_allowlist="admin@campus.edu",
    )

    mock_supabase = MagicMock()
    mock_supabase.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
        {
            "id": "user-123",
            "email": "admin@campus.edu",
            "full_name": "Campus Admin",
            "role": "user",
        }
    ]

    with (
        patch("app.core.auth.get_settings", return_value=mock_settings),
        patch("app.core.auth.get_supabase_admin", return_value=mock_supabase),
    ):
        response = client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {token}"}
        )

    assert response.status_code == 200
    assert response.json() == {
        "id": "user-123",
        "email": "admin@campus.edu",
        "full_name": "Campus Admin",
        "role": "admin",
    }
    mock_supabase.table.return_value.update.assert_called_once_with({"role": "admin"})


def test_update_profile_updates_name_only() -> None:
    from app.core.auth import AuthenticatedUser, get_current_user

    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="user-123",
        email="student@campus.edu",
        full_name="Old Name",
        role="user",
    )
    mock_supabase = MagicMock()
    try:
        with patch("app.main.get_supabase_admin", return_value=mock_supabase):
            res = client.patch(
                "/api/auth/me",
                json={
                    "full_name": "New Name",
                    "email": "hacked@evil.com",
                    "role": "admin",
                },
            )
        assert res.status_code == 200
        assert res.json() == {
            "id": "user-123",
            "email": "student@campus.edu",
            "full_name": "New Name",
            "role": "user",
        }
        mock_supabase.table.return_value.update.assert_called_once_with(
            {"full_name": "New Name"}
        )
    finally:
        app.dependency_overrides.clear()

