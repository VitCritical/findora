from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, get_current_user
from app.main import app

client = TestClient(app)


def _override_user() -> AuthenticatedUser:
    return AuthenticatedUser(
        id="user-1", email="student@campus.edu", full_name="Student", role="user"
    )


def test_create_lost_report() -> None:
    app.dependency_overrides[get_current_user] = _override_user
    mock_supabase = MagicMock()
    mock_supabase.table.return_value.insert.return_value.execute.return_value.data = [
        {
            "id": "rep-1",
            "user_id": "user-1",
            "title": "Black Sony Headphones",
            "description": "Left on 2nd floor quiet study desk",
            "private_details": "Red lightning sticker on left earcup",
            "category": "electronics",
            "location_zone": "Library",
            "location_detail": "2nd Floor",
            "occurred_at": "2026-12-08T10:00:00Z",
            "status": "open",
            "created_at": "2026-12-08T10:05:00Z",
        }
    ]

    try:
        with (
            patch("app.api.reports.get_supabase_admin", return_value=mock_supabase),
            patch("app.api.reports.run_detective_workflow"),
        ):
            response = client.post(
                "/api/reports/lost",
                json={
                    "title": "Black Sony Headphones",
                    "description": "Left on 2nd floor quiet study desk",
                    "private_details": "Red lightning sticker on left earcup",
                    "category": "electronics",
                    "location_zone": "Library",
                    "location_detail": "2nd Floor",
                    "occurred_at": "2026-12-08T10:00:00Z",
                    "image_paths": [],
                },
            )
        assert response.status_code == 201
        body = response.json()
        assert body["id"] == "rep-1"
        assert body["report_type"] == "lost"
        assert body["private_details"] == "Red lightning sticker on left earcup"
    finally:
        app.dependency_overrides.clear()


def test_browse_reports_strips_private_details() -> None:
    app.dependency_overrides[get_current_user] = _override_user
    mock_supabase = MagicMock()
    mock_supabase.table.return_value.select.return_value.in_.return_value.order.return_value.limit.return_value.execute.return_value.data = [
        {
            "id": "rep-2",
            "user_id": "other-user",
            "title": "Brown Leather Wallet",
            "description": "Found near cafeteria entrance",
            "category": "wallet_id",
            "location_zone": "Cafeteria",
            "location_detail": "Main Door",
            "occurred_at": "2026-12-08T09:00:00Z",
            "status": "open",
            "created_at": "2026-12-08T09:10:00Z",
        }
    ]

    try:
        with patch("app.api.reports.get_supabase_admin", return_value=mock_supabase):
            response = client.get("/api/reports/browse?report_type=found")
        assert response.status_code == 200
        items = response.json()
        assert len(items) == 1
        assert "private_details" not in items[0]
    finally:
        app.dependency_overrides.clear()

