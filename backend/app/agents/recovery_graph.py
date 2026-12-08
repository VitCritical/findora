import time
import uuid
from datetime import datetime, timezone
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.core.supabase_client import get_supabase_admin

RecoveryAction = Literal["approve", "reject", "dispute", "complete"]

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "pending_approval": {"approved_for_handover", "cancelled", "disputed"},
    "approved_for_handover": {"completed", "disputed", "cancelled"},
    "disputed": {"approved_for_handover", "cancelled"},
}

ACTION_TO_STATUS: dict[RecoveryAction, str] = {
    "approve": "approved_for_handover",
    "reject": "cancelled",
    "dispute": "disputed",
    "complete": "completed",
}


class RecoveryState(TypedDict):
    workflow_run_id: str
    match_id: str
    actor_id: str
    actor_role: str
    action: RecoveryAction
    handover_method: Literal["verified_meetup", "campus_desk"]
    handover_instructions: str
    note: str
    recovery_record: dict
    lost_report: dict
    found_report: dict
    target_status: str
    errors: list[str]


def validate_checkpoint(state: RecoveryState) -> dict:
    if state.get("actor_role") != "admin":
        return {
            "errors": [
                *state.get("errors", []),
                "Human-in-the-loop guardrail: only an admin can execute recovery transitions.",
            ]
        }

    supabase = get_supabase_admin()
    m_res = (
        supabase.table("potential_matches")
        .select("*")
        .eq("id", state["match_id"])
        .limit(1)
        .execute()
    )
    if not m_res.data:
        return {"errors": [*state.get("errors", []), "Match not found."]}
    match = m_res.data[0]

    l_res = (
        supabase.table("lost_reports")
        .select("id, user_id, title")
        .eq("id", match["lost_report_id"])
        .limit(1)
        .execute()
    )
    f_res = (
        supabase.table("found_reports")
        .select("id, user_id, title")
        .eq("id", match["found_report_id"])
        .limit(1)
        .execute()
    )
    if not (l_res.data and f_res.data):
        return {"errors": [*state.get("errors", []), "Reports not found."]}

    rec_res = (
        supabase.table("recovery_records")
        .select("*")
        .eq("match_id", state["match_id"])
        .limit(1)
        .execute()
    )
    if rec_res.data:
        record = rec_res.data[0]
    else:
        record = {
            "match_id": state["match_id"],
            "status": "pending_approval",
            "audit_trail": [],
        }

    current_status = record["status"]
    target_status = ACTION_TO_STATUS[state["action"]]
    allowed = ALLOWED_TRANSITIONS.get(current_status, set())
    if target_status not in allowed:
        return {
            "errors": [
                *state.get("errors", []),
                f"Invalid state transition from '{current_status}' to '{target_status}'.",
            ]
        }

    return {
        "recovery_record": record,
        "lost_report": l_res.data[0],
        "found_report": f_res.data[0],
        "target_status": target_status,
    }


def apply_recovery_update(state: RecoveryState) -> dict:
    if state.get("errors"):
        return {}

    supabase = get_supabase_admin()
    now_iso = datetime.now(timezone.utc).isoformat()
    record = state["recovery_record"]
    target_status = state["target_status"]

    audit_trail = list(record.get("audit_trail") or [])
    audit_trail.append(
        {
            "timestamp": now_iso,
            "actor_id": state["actor_id"],
            "actor_role": state["actor_role"],
            "action": state["action"],
            "handover_method": state["handover_method"],
            "note": state.get("note", ""),
        }
    )

    upsert_payload: dict = {
        "match_id": state["match_id"],
        "approved_by": state["actor_id"],
        "handover_method": state["handover_method"],
        "handover_instructions": state.get("handover_instructions") or None,
        "status": target_status,
        "audit_trail": audit_trail,
    }
    if target_status == "completed":
        upsert_payload["completed_at"] = now_iso

    updated = (
        supabase.table("recovery_records")
        .upsert(upsert_payload, on_conflict="match_id")
        .execute()
    ).data[0]

    # Sync match, verification session, and report statuses
    if state["action"] == "approve":
        supabase.table("potential_matches").update({"status": "verified"}).eq(
            "id", state["match_id"]
        ).execute()
        supabase.table("verification_sessions").update(
            {"status": "admin_approved"}
        ).eq("match_id", state["match_id"]).execute()
    elif state["action"] == "reject":
        supabase.table("potential_matches").update({"status": "rejected"}).eq(
            "id", state["match_id"]
        ).execute()
        supabase.table("verification_sessions").update(
            {"status": "admin_rejected"}
        ).eq("match_id", state["match_id"]).execute()
    elif state["action"] == "dispute":
        supabase.table("potential_matches").update({"status": "disputed"}).eq(
            "id", state["match_id"]
        ).execute()
    elif state["action"] == "complete":
        supabase.table("potential_matches").update({"status": "recovered"}).eq(
            "id", state["match_id"]
        ).execute()
        supabase.table("lost_reports").update({"status": "recovered"}).eq(
            "id", state["lost_report"]["id"]
        ).execute()
        supabase.table("found_reports").update({"status": "recovered"}).eq(
            "id", state["found_report"]["id"]
        ).execute()

    return {"recovery_record": updated}


def send_recovery_notifications(state: RecoveryState) -> dict:
    if state.get("errors"):
        return {}

    supabase = get_supabase_admin()
    lost_rep = state["lost_report"]
    found_rep = state["found_report"]
    action = state["action"]
    instructions = state.get("handover_instructions") or "Check your recovery status for details."

    if action == "approve":
        title = "Claim Approved for Handover"
        msg_lost = (
            f"Your claim for '{lost_rep['title']}' was approved! "
            f"Handover ({state['handover_method'].replace('_', ' ')}): {instructions}"
        )
        msg_found = (
            f"Ownership verified for '{found_rep['title']}'. "
            f"Handover ({state['handover_method'].replace('_', ' ')}): {instructions}"
        )
    elif action == "reject":
        title = "Ownership Claim Rejected"
        msg_lost = f"Your claim for '{lost_rep['title']}' was not approved by an administrator."
        msg_found = f"A pending claim on '{found_rep['title']}' was rejected."
    elif action == "dispute":
        title = "Claim Flagged for Dispute Review"
        msg_lost = f"Your claim for '{lost_rep['title']}' has been marked as disputed for manual review."
        msg_found = f"A claim on '{found_rep['title']}' is under dispute review."
    else:
        title = "Item Marked Recovered"
        msg_lost = f"'{lost_rep['title']}' has been marked as recovered. Case closed!"
        msg_found = f"'{found_rep['title']}' has been returned to its owner. Thank you!"

    supabase.table("notifications").insert(
        [
            {
                "user_id": lost_rep["user_id"],
                "match_id": state["match_id"],
                "type": f"recovery_{action}",
                "title": title,
                "message": msg_lost,
            },
            {
                "user_id": found_rep["user_id"],
                "match_id": state["match_id"],
                "type": f"recovery_{action}",
                "title": title,
                "message": msg_found,
            },
        ]
    ).execute()
    return {}


def build_recovery_graph():
    graph = StateGraph(RecoveryState)
    graph.add_node("validate_checkpoint", validate_checkpoint)
    graph.add_node("apply_recovery_update", apply_recovery_update)
    graph.add_node("send_recovery_notifications", send_recovery_notifications)

    graph.add_edge(START, "validate_checkpoint")
    graph.add_edge("validate_checkpoint", "apply_recovery_update")
    graph.add_edge("apply_recovery_update", "send_recovery_notifications")
    graph.add_edge("send_recovery_notifications", END)
    return graph.compile()


recovery_workflow = build_recovery_graph()


def run_recovery_workflow(
    match_id: str,
    actor_id: str,
    actor_role: str,
    action: RecoveryAction,
    handover_method: Literal["verified_meetup", "campus_desk"] = "verified_meetup",
    handover_instructions: str = "",
    note: str = "",
) -> RecoveryState:
    run_id = str(uuid.uuid4())
    start = time.monotonic()
    supabase = get_supabase_admin()

    result = recovery_workflow.invoke(
        {
            "workflow_run_id": run_id,
            "match_id": match_id,
            "actor_id": actor_id,
            "actor_role": actor_role,
            "action": action,
            "handover_method": handover_method,
            "handover_instructions": handover_instructions,
            "note": note,
            "recovery_record": {},
            "lost_report": {},
            "found_report": {},
            "target_status": "",
            "errors": [],
        }
    )
    duration_ms = int((time.monotonic() - start) * 1000)
    supabase.table("agent_execution_logs").insert(
        {
            "agent_name": "recovery",
            "workflow_run_id": run_id,
            "match_id": match_id,
            "status": "failed" if result.get("errors") else "completed",
            "input_summary": {"action": action, "actor_id": actor_id},
            "output_summary": {"target_status": result.get("target_status")},
            "error_message": "; ".join(result.get("errors", [])) or None,
            "duration_ms": duration_ms,
        }
    ).execute()
    return result

