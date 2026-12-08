from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.rate_limit import report_rate_limiter, verification_rate_limiter
from app.main import app

client = TestClient(app)


def _override_user() -> AuthenticatedUser:
    return AuthenticatedUser(
        id="user-sec-1", email="sec@campus.edu", full_name="Sec User", role="user"
    )


def _sample_report_payload(image_paths: list[str] | None = None) -> dict:
    return {
        "title": "Blue Hydroflask",
        "description": "Left near gym bleachers after intramural game",
        "category": "other",
        "location_zone": "Gym",
        "occurred_at": "2026-12-08T10:00:00Z",
        "image_paths": image_paths or [],
    }


def test_rejects_cross_user_or_traversal_image_paths() -> None:
    report_rate_limiter.reset()
    app.dependency_overrides[get_current_user] = _override_user
    try:
        res1 = client.post(
            "/api/reports/lost",
            json=_sample_report_payload(["other-user/secret.jpg"]),
        )
        assert res1.status_code == 400

        res2 = client.post(
            "/api/reports/lost",
            json=_sample_report_payload(["user-sec-1/../other-user/secret.jpg"]),
        )
        assert res2.status_code == 400
    finally:
        app.dependency_overrides.clear()


def test_duplicate_report_returns_409_unless_overridden() -> None:
    report_rate_limiter.reset()
    app.dependency_overrides[get_current_user] = _override_user
    mock_supabase = MagicMock()
    mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.in_.return_value.execute.return_value.data = [
        {"id": "existing-1", "title": "blue hydroflask"}
    ]
    mock_supabase.table.return_value.insert.return_value.execute.return_value.data = [
        {
            "id": "rep-new",
            "user_id": "user-sec-1",
            "title": "Blue Hydroflask",
            "description": "Left near gym bleachers after intramural game",
            "category": "other",
            "location_zone": "Gym",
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
            res_conflict = client.post(
                "/api/reports/lost", json=_sample_report_payload()
            )
            assert res_conflict.status_code == 409

            res_override = client.post(
                "/api/reports/lost?allow_duplicate=true",
                json=_sample_report_payload(),
            )
            assert res_override.status_code == 201
    finally:
        app.dependency_overrides.clear()


def test_verification_attempt_cap_enforced() -> None:
    verification_rate_limiter.reset()
    app.dependency_overrides[get_current_user] = _override_user
    mock_supabase = MagicMock()
    mock_supabase.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
        {
            "id": "sess-cap",
            "match_id": "m-1",
            "claimant_id": "user-sec-1",
            "status": "needs_info",
            "attempt_count": 4,
        }
    ]

    try:
        with patch("app.api.verifications.get_supabase_admin", return_value=mock_supabase):
            res = client.post(
                "/api/verifications/sess-cap/submit",
                json={"answers": [{"question_id": "q-1", "answer": "guess"}]},
            )
        assert res.status_code == 400
        assert "Maximum verification attempts" in res.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_rate_limiter_returns_429() -> None:
    report_rate_limiter.reset()
    app.dependency_overrides[get_current_user] = _override_user
    mock_supabase = MagicMock()
    mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.in_.return_value.execute.return_value.data = []
    mock_supabase.table.return_value.insert.return_value.execute.return_value.data = [
        {
            "id": "rep-rl",
            "user_id": "user-sec-1",
            "title": "Blue Hydroflask",
            "description": "Left near gym bleachers after intramural game",
            "category": "other",
            "location_zone": "Gym",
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
            for _ in range(10):
                r = client.post("/api/reports/lost", json=_sample_report_payload())
                assert r.status_code == 201
            r_11 = client.post("/api/reports/lost", json=_sample_report_payload())
            assert r_11.status_code == 429
    finally:
        report_rate_limiter.reset()
        app.dependency_overrides.clear()

