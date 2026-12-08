from fastapi import APIRouter, Depends

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.supabase_client import get_supabase_admin

router = APIRouter(prefix="/api/matches", tags=["matches"])


@router.get("/mine")
def list_my_matches(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[dict]:
    """Return potential matches involving the current user's lost or found reports."""
    supabase = get_supabase_admin()

    lost_ids_res = (
        supabase.table("lost_reports")
        .select("id")
        .eq("user_id", current_user.id)
        .execute()
    )
    found_ids_res = (
        supabase.table("found_reports")
        .select("id")
        .eq("user_id", current_user.id)
        .execute()
    )

    lost_ids = [r["id"] for r in (lost_ids_res.data or [])]
    found_ids = [r["id"] for r in (found_ids_res.data or [])]

    matches_by_id: dict[str, dict] = {}
    if lost_ids:
        res = (
            supabase.table("potential_matches")
            .select("*")
            .in_("lost_report_id", lost_ids)
            .order("match_score", desc=True)
            .execute()
        )
        for m in res.data or []:
            matches_by_id[m["id"]] = m

    if found_ids:
        res = (
            supabase.table("potential_matches")
            .select("*")
            .in_("found_report_id", found_ids)
            .order("match_score", desc=True)
            .execute()
        )
        for m in res.data or []:
            matches_by_id[m["id"]] = m

    enriched: list[dict] = []
    for m in matches_by_id.values():
        l_row = (
            supabase.table("lost_reports")
            .select("id, user_id, title, description, category, location_zone, occurred_at")
            .eq("id", m["lost_report_id"])
            .limit(1)
            .execute()
            .data
            or [{}]
        )[0]
        f_row = (
            supabase.table("found_reports")
            .select("id, user_id, title, description, category, location_zone, occurred_at")
            .eq("id", m["found_report_id"])
            .limit(1)
            .execute()
            .data
            or [{}]
        )[0]
        enriched.append(
            {
                "id": m["id"],
                "match_score": float(m["match_score"]),
                "score_breakdown": m["score_breakdown"],
                "detective_explanation": m["detective_explanation"],
                "status": m["status"],
                "created_at": m["created_at"],
                "is_claimant": l_row.get("user_id") == current_user.id,
                "lost_report": l_row,
                "found_report": f_row,
            }
        )

    enriched.sort(key=lambda x: x["match_score"], reverse=True)
    return enriched

