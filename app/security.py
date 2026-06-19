"""Admin security dependency."""
from __future__ import annotations

from fastapi import Header, HTTPException, status

from app.settings import get_settings


async def require_admin(x_admin_token: str = Header(default="")) -> None:
    settings = get_settings()
    if x_admin_token != settings.admin_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Admin-Token header.",
        )
