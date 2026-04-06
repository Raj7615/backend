from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.services.analytics_service import build_admin_overview


router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview")
def overview(db: DbSession, _: CurrentUser) -> dict:
    return build_admin_overview(db)
