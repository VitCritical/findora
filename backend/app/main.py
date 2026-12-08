from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.api.admin import router as admin_router
from app.api.matches import router as matches_router
from app.api.notifications import router as notifications_router
from app.api.reports import router as reports_router
from app.api.verifications import router as verifications_router
from app.core.auth import AuthenticatedUser, get_current_user
from app.core.config import get_settings
from app.core.supabase_client import get_supabase_admin

settings = get_settings()

app = FastAPI(
    title="FinDora — The Lost & Found Detective API",
    version="0.1.0",
    description="Multi-agent AI investigation backend for FinDora Lost & Found matching and verification.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(reports_router)
app.include_router(matches_router)
app.include_router(verifications_router)
app.include_router(notifications_router)
app.include_router(admin_router)


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    """Lightweight health check for local dev and PaaS readiness probes."""
    return {
        "status": "ok",
        "environment": settings.environment,
        "supabase_configured": str(bool(settings.supabase_url)).lower(),
    }


class UpdateProfileRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=100)


@app.get("/api/auth/me", response_model=AuthenticatedUser, tags=["auth"])
def read_current_user(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """Return the authenticated user's profile and resolved role."""
    return current_user


@app.patch("/api/auth/me", response_model=AuthenticatedUser, tags=["auth"])
def update_current_user(
    payload: UpdateProfileRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """Update the authenticated user's mutable profile info (full_name only; email/role immutable)."""
    clean_name = payload.full_name.strip()
    supabase = get_supabase_admin()
    supabase.table("profiles").update({"full_name": clean_name}).eq(
        "id", current_user.id
    ).execute()
    return AuthenticatedUser(
        id=current_user.id,
        email=current_user.email,
        full_name=clean_name,
        role=current_user.role,
    )

