from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, get_current_user
from app.main import app
from app.schemas.agents import (
    GeneratedQuestion,
    GeneratedQuestionsOutput,
    InvestigationEvaluationOutput,
    QuestionEvaluation,
)

client = TestClient(app)


def _override_claimant() -> AuthenticatedUser:
    return AuthenticatedUser(
        id="claimant-1", email="owner@campus.edu", full_name="Owner", role="user"
    )


def test_start_verification_strips_hints_and_guards_digits() -> None:
    app.dependency_overrides[get_current_user] = _override_claimant
    mock_supabase = MagicMock()

    # Match + lost/found reports
    def table_side_effect(name: str):
        tbl = MagicMock()
        if name == "potential_matches":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "m-1", "lost_report_id": "l-1", "found_report_id": "f-1"}
            ]
        elif name == "lost_reports":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "l-1", "user_id": "claimant-1", "title": "Wallet", "description": "Black wallet"}
            ]
        elif name == "found_reports":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {
                    "id": "f-1",
                    "user_id": "finder-1",
                    "title": "Black Wallet",
                    "description": "Found in Library",
                    "private_details": "Student ID ending 9842 inside",
                }
            ]
        elif name == "verification_sessions":
            tbl.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value.data = []
            tbl.insert.return_value.execute.return_value.data = [{"id": "sess-1"}]
        elif name == "verification_questions":
            tbl.insert.return_value.execute.return_value.data = [
                {
                    "id": "q-1",
                    "question_index": 0,
                    "question_text": "Can you state any identifying number, code, or specific detail on this item?",
                    "expected_evidence_hint": "9842",
                },
                {
                    "id": "q-2",
                    "question_index": 1,
                    "question_text": "What color is the inner lining?",
                    "expected_evidence_hint": "navy",
                },
            ]
        return tbl

    mock_supabase.table.side_effect = table_side_effect

    fake_generated = GeneratedQuestionsOutput(
        questions=[
            GeneratedQuestion(
                question_text="Does the ID inside end in 9842?",  # Should be caught by digit guard!
                expected_evidence_hint="ID ends in 9842",
            ),
            GeneratedQuestion(
                question_text="What color is the inner lining?",
                expected_evidence_hint="navy blue",
            ),
        ]
    )

    try:
        with (
            patch("app.api.verifications.get_supabase_admin", return_value=mock_supabase),
            patch("app.agents.investigation_graph.get_supabase_admin", return_value=mock_supabase),
            patch(
                "app.agents.investigation_graph.generate_verification_questions",
                return_value=fake_generated,
            ),
        ):
            res = client.post("/api/verifications/start", json={"match_id": "m-1"})

        assert res.status_code == 200
        body = res.json()
        assert body["session_id"] == "sess-1"
        assert len(body["questions"]) == 2
        for q in body["questions"]:
            assert "expected_evidence_hint" not in q
            assert "9842" not in q["question_text"]
    finally:
        app.dependency_overrides.clear()


def test_submit_verification_answers_recommends_without_auto_approving() -> None:
    app.dependency_overrides[get_current_user] = _override_claimant
    mock_supabase = MagicMock()

    def table_side_effect(name: str):
        tbl = MagicMock()
        if name == "verification_sessions":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "sess-1", "match_id": "m-1", "claimant_id": "claimant-1", "status": "awaiting_answers"}
            ]
        elif name == "potential_matches":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "m-1", "lost_report_id": "l-1", "found_report_id": "f-1"}
            ]
        elif name == "lost_reports":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "l-1", "user_id": "claimant-1", "title": "Wallet"}
            ]
        elif name == "found_reports":
            tbl.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "f-1", "user_id": "finder-1", "title": "Wallet", "private_details": "ID 9842"}
            ]
        elif name == "verification_questions":
            tbl.select.return_value.eq.return_value.order.return_value.execute.return_value.data = [
                {
                    "id": "q-1",
                    "question_index": 0,
                    "question_text": "What ID is inside?",
                    "expected_evidence_hint": "Student ID ending 9842",
                }
            ]
        return tbl

    mock_supabase.table.side_effect = table_side_effect

    fake_eval = InvestigationEvaluationOutput(
        overall_recommendation="recommended_approve",
        summary="Claimant accurately identified the hidden student ID number.",
        suspicion_flags=[],
        question_evaluations=[
            QuestionEvaluation(
                question_index=0,
                verdict="consistent",
                reasoning="Matches hidden ID 9842.",
            )
        ],
    )

    try:
        with (
            patch("app.api.verifications.get_supabase_admin", return_value=mock_supabase),
            patch("app.agents.investigation_graph.get_supabase_admin", return_value=mock_supabase),
            patch(
                "app.agents.investigation_graph.evaluate_verification_answers",
                return_value=fake_eval,
            ),
        ):
            res = client.post(
                "/api/verifications/sess-1/submit",
                json={"answers": [{"question_id": "q-1", "answer": "My ID ending in 9842"}]},
            )

        assert res.status_code == 200
        body = res.json()
        assert body["evaluation"]["overall_recommendation"] == "recommended_approve"
    finally:
        app.dependency_overrides.clear()

