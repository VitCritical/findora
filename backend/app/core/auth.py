from functools import lru_cache
import logging
from typing import Literal

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.supabase_client import get_supabase_admin

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


class AuthenticatedUser(BaseModel):
    id: str
    email: str
    full_name: str = ""
    role: Literal["user", "admin"] = "user"


@lru_cache
def _get_jwks_client(supabase_url: str) -> PyJWKClient:
    jwks_url = f"{supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
    return PyJWKClient(jwks_url, cache_keys=True)


def decode_supabase_jwt(token: str) -> dict:
    """Verify a Supabase Auth JWT using either JWKS (RS256/ES256) or HS256 secret."""
    settings = get_settings()
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token header.",
        ) from exc

    alg = header.get("alg", "HS256")
    decode_options = {"verify_aud": False}

    try:
        if alg == "HS256":
            if not settings.supabase_jwt_secret:
                raise jwt.InvalidTokenError("SUPABASE_JWT_SECRET not configured")
            return jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                leeway=10,
                options=decode_options,
            )

        if not settings.supabase_url:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="SUPABASE_URL is not configured for JWKS verification.",
            )
        signing_key = _get_jwks_client(settings.supabase_url).get_signing_key_from_jwt(
            token
        )
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=[alg],
            leeway=10,
            options=decode_options,
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
        ) from exc
    except jwt.PyJWTError as exc:
        logger.warning("Local JWT decode failed (alg=%s): %s", alg, exc)
        # Fallback: verify token directly with Supabase Auth API (handles legacy HS256 or custom keys)
        if settings.supabase_url and settings.supabase_service_role_key:
            try:
                user_resp = get_supabase_admin().auth.get_user(token)
                if user_resp and user_resp.user:
                    return {
                        "sub": user_resp.user.id,
                        "email": user_resp.user.email or "",
                        "user_metadata": user_resp.user.user_metadata or {},
                    }
            except Exception as sb_exc:
                logger.warning("Supabase auth.get_user fallback failed: %s", sb_exc)

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate authentication credentials.",
        ) from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedUser:
    """Extract and validate the current user from the Bearer JWT and sync profile role."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token.",
        )

    payload = decode_supabase_jwt(credentials.credentials)
    user_id = payload.get("sub")
    email = (payload.get("email") or "").strip().lower()
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject claim.",
        )

    settings = get_settings()
    supabase = get_supabase_admin()

    res = (
        supabase.table("profiles")
        .select("id, email, full_name, role")
        .eq("id", user_id)
        .limit(1)
        .execute()
    )
    rows = res.data or []
    is_allowlisted_admin = bool(email and email in settings.admin_emails)

    if not rows:
        role: Literal["user", "admin"] = "admin" if is_allowlisted_admin else "user"
        full_name = (payload.get("user_metadata") or {}).get("full_name", "")
        supabase.table("profiles").insert(
            {
                "id": user_id,
                "email": email,
                "full_name": full_name,
                "role": role,
            }
        ).execute()
        return AuthenticatedUser(
            id=user_id, email=email, full_name=full_name, role=role
        )

    profile = rows[0]
    role = profile.get("role", "user")
    if is_allowlisted_admin and role != "admin":
        role = "admin"
        supabase.table("profiles").update({"role": "admin"}).eq("id", user_id).execute()

    return AuthenticatedUser(
        id=profile["id"],
        email=profile.get("email") or email,
        full_name=profile.get("full_name") or "",
        role="admin" if role == "admin" else "user",
    )


def require_admin(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """Ensure the authenticated user holds the admin role."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required.",
        )
    return current_user

