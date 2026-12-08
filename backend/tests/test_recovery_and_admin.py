from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.agents.recovery_graph import recovery_workflow
from app.core.auth import AuthenticatedUser, get_current_user
from app.main import app

client = TestClient(app)


def _override_regular_user() -> AuthenticatedUser:
    return AuthenticatedUser(id="u-1", email="user@campus.edu", role="user")


def _override_admin_user() -> AuthenticatedUser:
    return AuthenticatedUser(id="admin-1", email="admin@campus.edu", role="admin")


def test_admin_endpoints_reject_non_admin() -> None:
    app.dependency_overrides[get_current_user] = _override_regular_user
    try:
        res = client.get("/api/admin/stats")
        assert res.status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_recovery_rejects_invalid_state_transition() -> None:
    mock_supabase = MagicMock()

    def table_side_effect(name: str):
        tbl = MagicMock()
        if name == "potential_matches":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "m-1", "lost_report_id": "l-1", "found_report_id": "f-1"}
            ]
        elif name == "lost_reports":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "l-1", "user_id": "u-lost", "title": "Wallet"}
            ]
        elif name == "found_reports":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "f-1", "user_id": "u-found", "title": "Wallet"}
            ]
        elif name == "recovery_records":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "rec-1", "match_id": "m-1", "status": "pending_approval", "audit_trail": []}
            ]
        return tbl

    mock_supabase.table.side_effect = table_side_effect

    with patch("app.agents.recovery_graph.get_supabase_admin", return_value=mock_supabase):
        result = recovery_workflow.invoke(
            {
                "workflow_run_id": "run-1",
                "match_id": "m-1",
                "actor_id": "admin-1",
                "actor_role": "admin",
                "action": "complete",  # Cannot jump directly from pending_approval to completed
                "handover_method": "campus_desk",
                "handover_instructions": "",
                "note": "",
                "recovery_record": {},
                "lost_report": {},
                "found_report": {},
                "target_status": "",
                "errors": [],
            }
        )

    assert result["errors"]
    assert "Invalid state transition" in result["errors"][0]


def test_admin_approve_recovery_succeeds() -> None:
    app.dependency_overrides[get_current_user] = _override_admin_user
    mock_supabase = MagicMock()

    def table_side_effect(name: str):
        tbl = MagicMock()
        if name == "potential_matches":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "m-1", "lost_report_id": "l-1", "found_report_id": "f-1"}
            ]
        elif name == "lost_reports":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "l-1", "user_id": "u-lost", "title": "Wallet"}
            ]
        elif name == "found_reports":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "f-1", "user_id": "u-found", "title": "Wallet"}
            ]
        elif name == "recovery_records":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "rec-1", "match_id": "m-1", "status": "pending_approval", "audit_trail": []}
            ]
            tbl.upsert.return_value.execute.return_value.data = [
                {"id": "rec-1", "match_id": "m-1", "status": "approved_for_handover"}
            ]
        return tbl

    mock_supabase.table.side_effect = table_side_effect

    try:
        with patch("app.agents.recovery_graph.get_supabase_admin", return_value=mock_supabase):
            res = client.post(
                "/api/admin/cases/m-1/decision",
                json={
                    "action": "approve",
                    "handover_method": "campus_desk",
                    "handover_instructions": "Pick up at Student Union Desk Room 102.",
                    "note": "Verified student ID.",
                },
            )
        assert res.status_code == 200
        assert res.json()["recovery_record"]["status"] == "approved_for_handover"
    finally:
        app.dependency_overrides.clear()

