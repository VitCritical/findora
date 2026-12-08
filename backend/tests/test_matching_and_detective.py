from unittest.mock import MagicMock, patch

from app.agents.detective_graph import detective_workflow
from app.schemas.agents import ExtractedAttributes
from app.services.matching_scorer import compute_match_score


def test_matching_scorer_strong_match() -> None:
    lost = {
        "category": "electronics",
        "location_zone": "Main Library",
        "occurred_at": "2026-12-08T10:00:00Z",
        "extracted_attributes": {
            "primary_color": "black",
            "brand_model": "Sony WH-1000XM4",
            "material": "matte plastic",
            "distinctive_features": ["red lightning sticker"],
            "image_quality": "clear",
        },
    }
    found = {
        "category": "electronics",
        "location_zone": "Main Library",
        "occurred_at": "2026-12-08T12:00:00Z",
        "extracted_attributes": {
            "primary_color": "black",
            "brand_model": "Sony WH-1000XM4",
            "material": "matte plastic",
            "distinctive_features": ["red sticker on earcup"],
            "image_quality": "clear",
        },
    }
    breakdown = compute_match_score(lost, found, semantic_similarity=0.88)
    assert breakdown.total_score >= 0.75
    assert breakdown.evidence_label == "Strong Evidence"
    assert not breakdown.conflict_flags


def test_matching_scorer_conflicts_and_blurry_image() -> None:
    lost = {
        "category": "wallet_id",
        "location_zone": "Library",
        "occurred_at": "2026-12-08T14:00:00Z",
        "extracted_attributes": {"primary_color": "brown", "image_quality": "blurry"},
    }
    found = {
        "category": "wallet_id",
        "location_zone": "Cafeteria",
        "occurred_at": "2026-12-08T09:00:00Z",
        "extracted_attributes": {"primary_color": "brown", "image_quality": "clear"},
    }
    breakdown = compute_match_score(lost, found, semantic_similarity=0.65)
    assert "incomplete_visual_evidence" in breakdown.conflict_flags
    assert "different_location_zone" in breakdown.conflict_flags
    assert "found_before_lost_reported" in breakdown.conflict_flags


def test_detective_workflow_end_to_end() -> None:
    mock_supabase = MagicMock()
    mock_supabase.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
        {
            "id": "lost-1",
            "user_id": "user-lost",
            "title": "Black Sony Headphones",
            "description": "Lost in Library 2nd floor",
            "category": "electronics",
            "location_zone": "Library",
            "occurred_at": "2026-12-08T10:00:00Z",
        }
    ]
    mock_supabase.table.return_value.select.return_value.eq.return_value.execute.return_value.data = []
    mock_supabase.rpc.return_value.execute.return_value.data = [
        {
            "id": "found-1",
            "user_id": "user-found",
            "title": "Over-ear black headphones",
            "description": "Found near Library desk",
            "category": "electronics",
            "location_zone": "Library",
            "occurred_at": "2026-12-08T11:30:00Z",
            "extracted_attributes": {"primary_color": "black", "image_quality": "clear"},
            "canonical_summary": "Category: electronics | Primary color: black",
            "similarity": 0.91,
        }
    ]
    mock_supabase.table.return_value.upsert.return_value.execute.return_value.data = [
        {"id": "match-1"}
    ]

    fake_attrs = ExtractedAttributes(
        category="electronics",
        item_type="headphones",
        primary_color="black",
        image_quality="no_image",
    )

    with (
        patch("app.agents.detective_graph.get_supabase_admin", return_value=mock_supabase),
        patch("app.agents.detective_graph.extract_item_attributes", return_value=fake_attrs),
        patch("app.agents.detective_graph.generate_embedding", return_value=[0.1] * 768),
        patch(
            "app.agents.detective_graph.explain_match",
            return_value="Both reports describe black electronics in the Library.",
        ),
    ):
        result = detective_workflow.invoke(
            {
                "workflow_run_id": "run-1",
                "report_id": "lost-1",
                "report_type": "lost",
                "report": {},
                "image_bytes_list": [],
                "canonical_summary": "",
                "embedding": [],
                "scored_matches": [],
                "errors": [],
            }
        )

    assert not result.get("errors")
    assert len(result["scored_matches"]) == 1
    mock_supabase.table.return_value.upsert.assert_called_once()
    mock_supabase.table.return_value.insert.assert_called()

