import re
import time
import uuid
from datetime import datetime, timezone
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.core.supabase_client import get_supabase_admin
from app.services.gemini_service import (
    evaluate_verification_answers,
    generate_verification_questions,
)


class InvestigationState(TypedDict):
    workflow_run_id: str
    mode: Literal["generate_questions", "evaluate_answers"]
    match_id: str
    claimant_id: str
    session_id: str
    answers: list[dict]
    lost_report: dict
    found_report: dict
    questions_out: list[dict]
    evaluation_out: dict
    errors: list[str]


def _contains_secret_digits(question_text: str, private_details: str | None) -> bool:
    """Ensure 4+ digit codes/IDs from private_details never leak into question_text."""
    if not private_details:
        return False
    secret_numbers = re.findall(r"\b\d{4,}\b", private_details)
    return any(num in question_text for num in secret_numbers)


def load_evidence(state: InvestigationState) -> dict:
    supabase = get_supabase_admin()
    m_res = (
        supabase.table("potential_matches")
        .select("*")
        .eq("id", state["match_id"])
        .limit(1)
        .execute()
    )
    matches = m_res.data or []
    if not matches:
        return {"errors": [*state.get("errors", []), "Match not found"]}
    match = matches[0]

    l_res = (
        supabase.table("lost_reports")
        .select("*")
        .eq("id", match["lost_report_id"])
        .limit(1)
        .execute()
    )
    f_res = (
        supabase.table("found_reports")
        .select("*")
        .eq("id", match["found_report_id"])
        .limit(1)
        .execute()
    )
    if not (l_res.data and f_res.data):
        return {"errors": [*state.get("errors", []), "Associated reports not found"]}

    return {"lost_report": l_res.data[0], "found_report": f_res.data[0]}


def node_generate_questions(state: InvestigationState) -> dict:
    if state.get("errors"):
        return {}

    supabase = get_supabase_admin()
    lost_rep = state["lost_report"]
    found_rep = state["found_report"]

    generated = generate_verification_questions(lost_rep, found_rep)
    private_details = found_rep.get("private_details")

    sanitized_questions: list[dict] = []
    for idx, q in enumerate(generated.questions):
        q_text = q.question_text
        if _contains_secret_digits(q_text, private_details):
            q_text = "Can you state any identifying number, code, or specific detail on this item?"
        sanitized_questions.append(
            {
                "question_index": idx,
                "question_text": q_text,
                "expected_evidence_hint": q.expected_evidence_hint,
            }
        )

    sess_res = (
        supabase.table("verification_sessions")
        .insert(
            {
                "match_id": state["match_id"],
                "claimant_id": state["claimant_id"],
                "status": "awaiting_answers",
                "attempt_count": 1,
            }
        )
        .execute()
    )
    session_id = sess_res.data[0]["id"]

    q_rows = [
        {
            "session_id": session_id,
            "question_index": q["question_index"],
            "question_text": q["question_text"],
            "expected_evidence_hint": q["expected_evidence_hint"],
        }
        for q in sanitized_questions
    ]
    inserted_q = supabase.table("verification_questions").insert(q_rows).execute().data or []

    supabase.table("potential_matches").update({"status": "verifying"}).eq(
        "id", state["match_id"]
    ).execute()

    public_questions = [
        {
            "id": row["id"],
            "question_index": row["question_index"],
            "question_text": row["question_text"],
        }
        for row in inserted_q
    ]
    return {"session_id": session_id, "questions_out": public_questions}


def node_evaluate_answers(state: InvestigationState) -> dict:
    if state.get("errors"):
        return {}

    supabase = get_supabase_admin()
    session_id = state["session_id"]

    q_res = (
        supabase.table("verification_questions")
        .select("*")
        .eq("session_id", session_id)
        .order("question_index")
        .execute()
    )
    db_questions = q_res.data or []
    answer_map = {a["question_id"]: a["answer"] for a in state.get("answers", [])}

    qa_pairs: list[dict] = []
    for q in db_questions:
        ans = answer_map.get(q["id"], "").strip()
        qa_pairs.append(
            {
                "id": q["id"],
                "question_index": q["question_index"],
                "question_text": q["question_text"],
                "expected_evidence_hint": q["expected_evidence_hint"],
                "claimant_answer": ans,
            }
        )

    eval_out = evaluate_verification_answers(
        lost_report=state["lost_report"],
        found_report=state["found_report"],
        qa_pairs=qa_pairs,
    )

    now_iso = datetime.now(timezone.utc).isoformat()
    eval_by_idx = {e.question_index: e for e in eval_out.question_evaluations}
    for pair in qa_pairs:
        ev = eval_by_idx.get(pair["question_index"])
        supabase.table("verification_questions").update(
            {
                "claimant_answer": pair["claimant_answer"],
                "evaluation_result": ev.model_dump() if ev else None,
                "answered_at": now_iso,
            }
        ).eq("id", pair["id"]).execute()

    rec = eval_out.overall_recommendation
    if rec == "recommended_approve":
        sess_status = "recommended_approve"
    elif rec == "needs_info":
        sess_status = "needs_info"
    elif rec == "suspicious":
        sess_status = "suspicious"
    else:
        sess_status = "under_review"

    supabase.table("verification_sessions").update(
        {
            "status": sess_status,
            "agent_assessment": eval_out.model_dump(),
        }
    ).eq("id", session_id).execute()

    if rec in ("recommended_approve", "suspicious", "escalate_dispute"):
        supabase.table("recovery_records").upsert(
            {
                "match_id": state["match_id"],
                "status": "pending_approval",
                "audit_trail": [
                    {
                        "timestamp": now_iso,
                        "actor": "investigation_agent",
                        "action": f"recommendation:{rec}",
                        "note": eval_out.summary,
                    }
                ],
            },
            on_conflict="match_id",
        ).execute()

    supabase.table("notifications").insert(
        {
            "user_id": state["claimant_id"],
            "match_id": state["match_id"],
            "type": "verification_evaluated",
            "title": "Verification Submitted",
            "message": f"Your ownership answers have been reviewed ({sess_status.replace('_', ' ')}).",
        }
    ).execute()

    return {"evaluation_out": eval_out.model_dump()}


def _route_mode(state: InvestigationState) -> str:
    if state.get("errors"):
        return "end"
    return (
        "generate_questions"
        if state["mode"] == "generate_questions"
        else "evaluate_answers"
    )


def build_investigation_graph():
    graph = StateGraph(InvestigationState)
    graph.add_node("load_evidence", load_evidence)
    graph.add_node("generate_questions", node_generate_questions)
    graph.add_node("evaluate_answers", node_evaluate_answers)

    graph.add_edge(START, "load_evidence")
    graph.add_conditional_edges(
        "load_evidence",
        _route_mode,
        {
            "generate_questions": "generate_questions",
            "evaluate_answers": "evaluate_answers",
            "end": END,
        },
    )
    graph.add_edge("generate_questions", END)
    graph.add_edge("evaluate_answers", END)
    return graph.compile()


investigation_workflow = build_investigation_graph()


def run_investigation_workflow(
    mode: Literal["generate_questions", "evaluate_answers"],
    match_id: str,
    claimant_id: str,
    session_id: str = "",
    answers: list[dict] | None = None,
) -> InvestigationState:
    run_id = str(uuid.uuid4())
    start = time.monotonic()
    supabase = get_supabase_admin()

    result = investigation_workflow.invoke(
        {
            "workflow_run_id": run_id,
            "mode": mode,
            "match_id": match_id,
            "claimant_id": claimant_id,
            "session_id": session_id,
            "answers": answers or [],
            "lost_report": {},
            "found_report": {},
            "questions_out": [],
            "evaluation_out": {},
            "errors": [],
        }
    )
    duration_ms = int((time.monotonic() - start) * 1000)
    supabase.table("agent_execution_logs").insert(
        {
            "agent_name": "investigation",
            "workflow_run_id": run_id,
            "match_id": match_id,
            "status": "failed" if result.get("errors") else "completed",
            "input_summary": {"mode": mode, "session_id": session_id},
            "output_summary": result.get("evaluation_out") or {"questions": len(result.get("questions_out", []))},
            "error_message": "; ".join(result.get("errors", [])) or None,
            "duration_ms": duration_ms,
        }
    ).execute()
    return result

