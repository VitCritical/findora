from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.agents.recovery_graph import RecoveryAction, run_recovery_workflow
from app.core.auth import AuthenticatedUser, require_admin
from app.core.supabase_client import get_supabase_admin

router = APIRouter(prefix="/api/admin", tags=["admin"])


class AdminDecisionRequest(BaseModel):
    action: RecoveryAction
    handover_method: Literal["verified_meetup", "campus_desk"] = "verified_meetup"
    handover_instructions: str = Field(default="", max_length=500)
    note: str = Field(default="", max_length=500)


@router.get("/stats")
def get_platform_stats(
    _admin: AuthenticatedUser = Depends(require_admin),
) -> dict:
    supabase = get_supabase_admin()
    lost_count = len((supabase.table("lost_reports").select("id").execute()).data or [])
    found_count = len((supabase.table("found_reports").select("id").execute()).data or [])
    matches = (supabase.table("potential_matches").select("id, status").execute()).data or []
    recovered_count = sum(1 for m in matches if m["status"] == "recovered")
    pending_reviews = sum(
        1 for m in matches if m["status"] in ("verifying", "disputed", "pending")
    )
    return {
        "lost_reports": lost_count,
        "found_reports": found_count,
        "potential_matches": len(matches),
        "recovered_items": recovered_count,
        "pending_reviews": pending_reviews,
    }


@router.get("/cases")
def list_admin_cases(
    _admin: AuthenticatedUser = Depends(require_admin),
) -> list[dict]:
    """Return matches with full evidence, private details, Q&A, and recovery state for admins."""
    supabase = get_supabase_admin()
    matches = (
        supabase.table("potential_matches")
        .select("*")
        .order("created_at", desc=True)
        .limit(50)
        .execute()
    ).data or []

    cases: list[dict] = []
    for m in matches:
        lost_rep = (
            supabase.table("lost_reports")
            .select("id, user_id, title, description, private_details, category, location_zone, occurred_at, status")
            .eq("id", m["lost_report_id"])
            .limit(1)
            .execute()
            .data
            or [{}]
        )[0]
        found_rep = (
            supabase.table("found_reports")
            .select("id, user_id, title, description, private_details, category, location_zone, occurred_at, status")
            .eq("id", m["found_report_id"])
            .limit(1)
            .execute()
            .data
            or [{}]
        )[0]
        sessions = (
            supabase.table("verification_sessions")
            .select("*")
            .eq("match_id", m["id"])
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        ).data or []
        session = sessions[0] if sessions else None
        questions = []
        if session:
            questions = (
                supabase.table("verification_questions")
                .select("*")
                .eq("session_id", session["id"])
                .order("question_index")
                .execute()
            ).data or []

        rec_rows = (
            supabase.table("recovery_records")
            .select("*")
            .eq("match_id", m["id"])
            .limit(1)
            .execute()
        ).data or []

        cases.append(
            {
                "match": m,
                "lost_report": lost_rep,
                "found_report": found_rep,
                "verification_session": session,
                "verification_questions": questions,
                "recovery_record": rec_rows[0] if rec_rows else None,
            }
        )
    return cases


@router.post("/cases/{match_id}/decision")
def decide_case(
    match_id: str,
    payload: AdminDecisionRequest,
    admin: AuthenticatedUser = Depends(require_admin),
) -> dict:
    result = run_recovery_workflow(
        match_id=match_id,
        actor_id=admin.id,
        actor_role=admin.role,
        action=payload.action,
        handover_method=payload.handover_method,
        handover_instructions=payload.handover_instructions,
        note=payload.note,
    )
    if result.get("errors"):
        raise HTTPException(status_code=400, detail="; ".join(result["errors"]))
    return {"recovery_record": result["recovery_record"]}

