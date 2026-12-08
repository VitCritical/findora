from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status

from app.agents.detective_graph import run_detective_workflow
from app.core.auth import AuthenticatedUser, get_current_user
from app.core.supabase_client import get_supabase_admin
from app.schemas.reports import (
    ReportCategory,
    ReportCreateRequest,
    ReportOwnerResponse,
    ReportPublicResponse,
    ReportType,
)

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _table_for(report_type: ReportType) -> str:
    return "lost_reports" if report_type == "lost" else "found_reports"


def _fk_col_for(report_type: ReportType) -> str:
    return "lost_report_id" if report_type == "lost" else "found_report_id"


def _create_report(
    report_type: ReportType,
    payload: ReportCreateRequest,
    current_user: AuthenticatedUser,
) -> ReportOwnerResponse:
    supabase = get_supabase_admin()
    table = _table_for(report_type)
    fk_col = _fk_col_for(report_type)

    insert_data = {
        "user_id": current_user.id,
        "title": payload.title.strip(),
        "description": payload.description.strip(),
        "private_details": payload.private_details.strip()
        if payload.private_details
        else None,
        "category": payload.category,
        "location_zone": payload.location_zone.strip(),
        "location_detail": payload.location_detail.strip()
        if payload.location_detail
        else None,
        "occurred_at": payload.occurred_at.isoformat(),
    }

    res = supabase.table(table).insert(insert_data).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create report.",
        )

    row = rows[0]
    if payload.image_paths:
        image_rows = [
            {fk_col: row["id"], "storage_path": path} for path in payload.image_paths
        ]
        supabase.table("item_images").insert(image_rows).execute()

    return ReportOwnerResponse(
        id=row["id"],
        report_type=report_type,
        user_id=row["user_id"],
        title=row["title"],
        description=row["description"],
        private_details=row.get("private_details"),
        category=row["category"],
        location_zone=row["location_zone"],
        location_detail=row.get("location_detail"),
        occurred_at=row["occurred_at"],
        status=row["status"],
        created_at=row["created_at"],
        image_paths=payload.image_paths,
    )


@router.post(
    "/lost",
    response_model=ReportOwnerResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_lost_report(
    payload: ReportCreateRequest,
    background_tasks: BackgroundTasks,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ReportOwnerResponse:
    created = _create_report("lost", payload, current_user)
    background_tasks.add_task(run_detective_workflow, created.id, "lost")
    return created


@router.post(
    "/found",
    response_model=ReportOwnerResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_found_report(
    payload: ReportCreateRequest,
    background_tasks: BackgroundTasks,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ReportOwnerResponse:
    created = _create_report("found", payload, current_user)
    background_tasks.add_task(run_detective_workflow, created.id, "found")
    return created


@router.get("/mine", response_model=list[ReportOwnerResponse])
def list_my_reports(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[ReportOwnerResponse]:
    supabase = get_supabase_admin()
    results: list[ReportOwnerResponse] = []

    for r_type in ("lost", "found"):
        table = _table_for(r_type)
        res = (
            supabase.table(table)
            .select("*")
            .eq("user_id", current_user.id)
            .order("created_at", desc=True)
            .execute()
        )
        for row in res.data or []:
            results.append(
                ReportOwnerResponse(
                    id=row["id"],
                    report_type=r_type,
                    user_id=row["user_id"],
                    title=row["title"],
                    description=row["description"],
                    private_details=row.get("private_details"),
                    category=row["category"],
                    location_zone=row["location_zone"],
                    location_detail=row.get("location_detail"),
                    occurred_at=row["occurred_at"],
                    status=row["status"],
                    created_at=row["created_at"],
                    image_paths=[],
                )
            )

    results.sort(key=lambda r: r.created_at, reverse=True)
    return results


@router.get("/browse", response_model=list[ReportPublicResponse])
def browse_reports(
    report_type: ReportType | None = Query(default=None),
    category: ReportCategory | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[ReportPublicResponse]:
    """Browse open/matched reports without exposing private_details."""
    supabase = get_supabase_admin()
    types_to_query: tuple[ReportType, ...] = (
        (report_type,) if report_type else ("lost", "found")
    )
    results: list[ReportPublicResponse] = []

    for r_type in types_to_query:
        table = _table_for(r_type)
        query = (
            supabase.table(table)
            .select(
                "id, user_id, title, description, category, location_zone, "
                "location_detail, occurred_at, status, created_at"
            )
            .in_("status", ["open", "matched", "in_verification"])
            .order("created_at", desc=True)
            .limit(limit)
        )
        if category:
            query = query.eq("category", category)

        res = query.execute()
        for row in res.data or []:
            results.append(
                ReportPublicResponse(
                    id=row["id"],
                    report_type=r_type,
                    user_id=row["user_id"],
                    title=row["title"],
                    description=row["description"],
                    category=row["category"],
                    location_zone=row["location_zone"],
                    location_detail=row.get("location_detail"),
                    occurred_at=row["occurred_at"],
                    status=row["status"],
                    created_at=row["created_at"],
                    image_paths=[],
                )
            )

    results.sort(key=lambda r: r.created_at, reverse=True)
    return results[:limit]

