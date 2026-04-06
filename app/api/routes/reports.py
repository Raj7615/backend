from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, DbSession
from app.models import Farm, FarmMember, Report
from app.schemas.report import ReportRead


router = APIRouter(prefix="/reports", tags=["reports"])


def _ensure_report_access(db: DbSession, report_id: str, user_id: str) -> Report:
    report = db.scalar(
        select(Report)
        .options(selectinload(Report.insights), selectinload(Report.farm))
        .where(Report.id == report_id)
    )
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    if report.farm.user_id == user_id:
        return report

    membership = db.scalar(
        select(FarmMember).where(FarmMember.farm_id == report.farm_id, FarmMember.user_id == user_id)
    )
    if membership is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Report access denied")
    return report


@router.get("/", response_model=list[ReportRead])
def list_reports(
    db: DbSession,
    user: CurrentUser,
    farm_id: str | None = Query(default=None),
) -> list[ReportRead]:
    stmt = (
        select(Report)
        .options(selectinload(Report.insights), selectinload(Report.farm))
        .join(Farm, Report.farm_id == Farm.id)
        .outerjoin(FarmMember, FarmMember.farm_id == Farm.id)
        .where(or_(Farm.user_id == user.id, FarmMember.user_id == user.id))
    )
    if farm_id:
        stmt = stmt.where(Report.farm_id == farm_id)
    reports = list(db.scalars(stmt.order_by(Report.report_date.desc(), Report.created_at.desc())))
    unique_reports = {report.id: report for report in reports}
    return [ReportRead.model_validate(report) for report in unique_reports.values()]


@router.get("/{report_id}", response_model=ReportRead)
def get_report(report_id: str, db: DbSession, user: CurrentUser) -> ReportRead:
    report = _ensure_report_access(db, report_id, user.id)
    return ReportRead.model_validate(report)
