from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.agents.investigation_graph import run_investigation_workflow
from app.core.auth import AuthenticatedUser, get_current_user
from app.core.rate_limit import verification_rate_limiter
from app.core.supabase_client import get_supabase_admin

MAX_VERIFICATION_ATTEMPTS = 3

router = APIRouter(prefix="/api/verifications", tags=["verifications"])


class StartVerificationRequest(BaseModel):
    match_id: str


class AnswerItem(BaseModel):
    question_id: str
    answer: str = Field(..., min_length=1, max_length=1000)


class SubmitAnswersRequest(BaseModel):
    answers: list[AnswerItem] = Field(..., min_length=1, max_length=5)


@router.post("/start")
def start_verification(
    payload: StartVerificationRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Start or resume an ownership verification session for a lost-report owner."""
    verification_rate_limiter.check(f"start:{current_user.id}")
    supabase = get_supabase_admin()

    match_res = (
        supabase.table("potential_matches")
        .select("*")
        .eq("id", payload.match_id)
        .limit(1)
        .execute()
    )
    matches = match_res.data or []
    if not matches:
        raise HTTPException(status_code=404, detail="Match not found.")
    match = matches[0]

    lost_res = (
        supabase.table("lost_reports")
        .select("user_id")
        .eq("id", match["lost_report_id"])
        .limit(1)
        .execute()
    )
    if not lost_res.data or lost_res.data[0]["user_id"] != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the lost-item owner can initiate a claim.",
        )

    existing = (
        supabase.table("verification_sessions")
        .select("*")
        .eq("match_id", payload.match_id)
        .eq("claimant_id", current_user.id)
        .limit(1)
        .execute()
    ).data or []

    if existing:
        sess = existing[0]
        q_rows = (
            supabase.table("verification_questions")
            .select("id, question_index, question_text, claimant_answer")
            .eq("session_id", sess["id"])
            .order("question_index")
            .execute()
        ).data or []
        return {
            "session_id": sess["id"],
            "status": sess["status"],
            "questions": q_rows,
            "agent_assessment": sess.get("agent_assessment"),
        }

    result = run_investigation_workflow(
        mode="generate_questions",
        match_id=payload.match_id,
        claimant_id=current_user.id,
    )
    if result.get("errors"):
        raise HTTPException(status_code=500, detail="; ".join(result["errors"]))

    return {
        "session_id": result["session_id"],
        "status": "awaiting_answers",
        "questions": result["questions_out"],
    }


@router.post("/{session_id}/submit")
def submit_verification_answers(
    session_id: str,
    payload: SubmitAnswersRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Submit claimant answers and run the Investigation Agent evaluation."""
    verification_rate_limiter.check(f"submit:{current_user.id}")
    supabase = get_supabase_admin()
    sess_res = (
        supabase.table("verification_sessions")
        .select("*")
        .eq("id", session_id)
        .limit(1)
        .execute()
    )
    sessions = sess_res.data or []
    if not sessions:
        raise HTTPException(status_code=404, detail="Verification session not found.")
    sess = sessions[0]

    if sess["claimant_id"] != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized for this session.")
    if sess["status"] in ("admin_approved", "admin_rejected"):
        raise HTTPException(status_code=400, detail="Session is already finalized.")
    attempt_count = int(sess.get("attempt_count") or 1)
    if attempt_count > MAX_VERIFICATION_ATTEMPTS:
        raise HTTPException(
            status_code=400,
            detail="Maximum verification attempts reached. Case is awaiting admin review.",
        )

    supabase.table("verification_sessions").update(
        {"attempt_count": attempt_count + 1}
    ).eq("id", session_id).execute()

    result = run_investigation_workflow(
        mode="evaluate_answers",
        match_id=sess["match_id"],
        claimant_id=current_user.id,
        session_id=session_id,
        answers=[a.model_dump() for a in payload.answers],
    )
    if result.get("errors"):
        raise HTTPException(status_code=500, detail="; ".join(result["errors"]))

    return {
        "session_id": session_id,
        "evaluation": result["evaluation_out"],
    }

