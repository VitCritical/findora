import time
import uuid
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.core.supabase_client import get_supabase_admin
from app.schemas.reports import ReportType
from app.services.gemini_service import (
    build_canonical_summary,
    explain_match,
    extract_item_attributes,
    generate_embedding,
)
from app.services.matching_scorer import compute_match_score

MATCH_THRESHOLD = 0.45


class DetectiveState(TypedDict):
    workflow_run_id: str
    report_id: str
    report_type: ReportType
    report: dict
    image_bytes_list: list[bytes]
    canonical_summary: str
    embedding: list[float]
    scored_matches: list[dict]
    errors: list[str]


def _table_for(report_type: ReportType) -> str:
    return "lost_reports" if report_type == "lost" else "found_reports"


def _fk_col_for(report_type: ReportType) -> str:
    return "lost_report_id" if report_type == "lost" else "found_report_id"


def fetch_report_and_images(state: DetectiveState) -> dict:
    supabase = get_supabase_admin()
    table = _table_for(state["report_type"])
    fk_col = _fk_col_for(state["report_type"])

    res = supabase.table(table).select("*").eq("id", state["report_id"]).limit(1).execute()
    rows = res.data or []
    if not rows:
        return {"errors": [*state.get("errors", []), f"Report {state['report_id']} not found"]}

    report = rows[0]
    img_res = (
        supabase.table("item_images")
        .select("storage_path")
        .eq(fk_col, state["report_id"])
        .execute()
    )
    image_bytes_list: list[bytes] = []
    for img_row in img_res.data or []:
        try:
            raw = supabase.storage.from_("item-images").download(img_row["storage_path"])
            if raw:
                image_bytes_list.append(raw)
        except Exception:
            # Missing or unreadable image falls back gracefully to text-only extraction
            continue

    return {"report": report, "image_bytes_list": image_bytes_list}


def extract_and_embed(state: DetectiveState) -> dict:
    if state.get("errors") or not state.get("report"):
        return {}

    supabase = get_supabase_admin()
    report = state["report"]
    attrs = extract_item_attributes(
        title=report["title"],
        description=report["description"],
        category=report["category"],
        image_bytes_list=state.get("image_bytes_list", []),
    )
    summary = build_canonical_summary(
        title=report["title"],
        description=report["description"],
        location_zone=report["location_zone"],
        attrs=attrs,
    )
    embedding = generate_embedding(summary)

    table = _table_for(state["report_type"])
    supabase.table(table).update(
        {
            "extracted_attributes": attrs.model_dump(),
            "canonical_summary": summary,
            "embedding": embedding,
        }
    ).eq("id", state["report_id"]).execute()

    updated_report = {**report, "extracted_attributes": attrs.model_dump(), "canonical_summary": summary}
    return {"report": updated_report, "canonical_summary": summary, "embedding": embedding}


def search_and_score(state: DetectiveState) -> dict:
    if state.get("errors") or not state.get("embedding"):
        return {}

    supabase = get_supabase_admin()
    report = state["report"]
    rpc_name = "match_found_reports" if state["report_type"] == "lost" else "match_lost_reports"

    res = supabase.rpc(
        rpc_name,
        {
            "query_embedding": state["embedding"],
            "match_count": 15,
            "filter_category": None,
        },
    ).execute()

    candidates = res.data or []
    scored: list[dict] = []
    for cand in candidates:
        if cand["user_id"] == report["user_id"]:
            continue  # Skip self-matches

        if state["report_type"] == "lost":
            lost_rep, found_rep = report, cand
        else:
            lost_rep, found_rep = cand, report

        breakdown = compute_match_score(
            lost_report=lost_rep,
            found_report=found_rep,
            semantic_similarity=float(cand.get("similarity") or 0.0),
        )
        if breakdown.total_score >= MATCH_THRESHOLD:
            scored.append(
                {
                    "lost_report": lost_rep,
                    "found_report": found_rep,
                    "breakdown": breakdown,
                }
            )

    scored.sort(key=lambda x: x["breakdown"].total_score, reverse=True)
    top_matches = scored[:5]

    for item in top_matches:
        item["explanation"] = explain_match(
            lost_summary=item["lost_report"].get("canonical_summary") or item["lost_report"]["title"],
            found_summary=item["found_report"].get("canonical_summary") or item["found_report"]["title"],
            breakdown=item["breakdown"],
        )

    return {"scored_matches": top_matches}


def persist_matches_and_notify(state: DetectiveState) -> dict:
    if state.get("errors") or not state.get("scored_matches"):
        return {}

    supabase = get_supabase_admin()
    for item in state["scored_matches"]:
        lost_rep = item["lost_report"]
        found_rep = item["found_report"]
        breakdown = item["breakdown"]

        match_res = (
            supabase.table("potential_matches")
            .upsert(
                {
                    "lost_report_id": lost_rep["id"],
                    "found_report_id": found_rep["id"],
                    "match_score": breakdown.total_score,
                    "score_breakdown": breakdown.model_dump(),
                    "detective_explanation": item["explanation"],
                    "status": "pending",
                },
                on_conflict="lost_report_id,found_report_id",
            )
            .execute()
        )
        match_id = (match_res.data or [{}])[0].get("id")

        supabase.table("notifications").insert(
            [
                {
                    "user_id": lost_rep["user_id"],
                    "match_id": match_id,
                    "type": "match_found",
                    "title": "Potential Match Discovered",
                    "message": (
                        f"A found item may match your lost '{lost_rep['title']}' "
                        f"({breakdown.evidence_label}). Start verification to claim it."
                    ),
                },
                {
                    "user_id": found_rep["user_id"],
                    "match_id": match_id,
                    "type": "match_found",
                    "title": "Potential Owner Identified",
                    "message": (
                        f"A lost report may match the '{found_rep['title']}' you found "
                        f"({breakdown.evidence_label})."
                    ),
                },
            ]
        ).execute()

    return {}


def build_detective_graph():
    graph = StateGraph(DetectiveState)
    graph.add_node("fetch_report_and_images", fetch_report_and_images)
    graph.add_node("extract_and_embed", extract_and_embed)
    graph.add_node("search_and_score", search_and_score)
    graph.add_node("persist_matches_and_notify", persist_matches_and_notify)

    graph.add_edge(START, "fetch_report_and_images")
    graph.add_edge("fetch_report_and_images", "extract_and_embed")
    graph.add_edge("extract_and_embed", "search_and_score")
    graph.add_edge("search_and_score", "persist_matches_and_notify")
    graph.add_edge("persist_matches_and_notify", END)
    return graph.compile()


detective_workflow = build_detective_graph()


def run_detective_workflow(report_id: str, report_type: ReportType) -> None:
    """Entrypoint for FastAPI BackgroundTasks to run the Detective Agent."""
    run_id = str(uuid.uuid4())
    start = time.monotonic()
    supabase = get_supabase_admin()

    try:
        result = detective_workflow.invoke(
            {
                "workflow_run_id": run_id,
                "report_id": report_id,
                "report_type": report_type,
                "report": {},
                "image_bytes_list": [],
                "canonical_summary": "",
                "embedding": [],
                "scored_matches": [],
                "errors": [],
            }
        )
        duration_ms = int((time.monotonic() - start) * 1000)
        supabase.table("agent_execution_logs").insert(
            {
                "agent_name": "detective",
                "workflow_run_id": run_id,
                "report_id": report_id,
                "status": "failed" if result.get("errors") else "completed",
                "input_summary": {"report_type": report_type},
                "output_summary": {"matches_found": len(result.get("scored_matches", []))},
                "error_message": "; ".join(result.get("errors", [])) or None,
                "duration_ms": duration_ms,
            }
        ).execute()
    except Exception as exc:
        duration_ms = int((time.monotonic() - start) * 1000)
        supabase.table("agent_execution_logs").insert(
            {
                "agent_name": "detective",
                "workflow_run_id": run_id,
                "report_id": report_id,
                "status": "failed",
                "input_summary": {"report_type": report_type},
                "error_message": str(exc)[:500],
                "duration_ms": duration_ms,
            }
        ).execute()

