from __future__ import annotations

from datetime import date, datetime

from app.models import InsightSeverity
from app.schemas.common import ORMModel


class InsightRead(ORMModel):
    id: str
    report_id: str
    category: str | None
    message: str
    severity: InsightSeverity | None
    created_at: datetime | None


class ReportRead(ORMModel):
    id: str
    farm_id: str
    report_date: date
    ndvi: float | None
    soil_moisture: float | None
    temperature: float | None
    health_status: str | None
    created_at: datetime | None
    insights: list[InsightRead] = []
