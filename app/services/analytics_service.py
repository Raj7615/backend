from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Farm, FarmBoundary, FarmMember, Insight, Report, User
from app.services.mongo_service import mongo_service


def build_admin_overview(db: Session) -> dict:
    latest_health_status = db.scalar(select(Report.health_status).order_by(Report.created_at.desc()))
    return {
        "users_count": db.scalar(select(func.count()).select_from(User)) or 0,
        "farms_count": db.scalar(select(func.count()).select_from(Farm).where(Farm.deleted_at.is_(None))) or 0,
        "farm_members_count": db.scalar(select(func.count()).select_from(FarmMember)) or 0,
        "farm_boundaries_count": db.scalar(select(func.count()).select_from(FarmBoundary)) or 0,
        "reports_count": db.scalar(select(func.count()).select_from(Report)) or 0,
        "insights_count": db.scalar(select(func.count()).select_from(Insight)) or 0,
        "latest_health_status": latest_health_status,
        "mongo_collections": {
            "activity_logs": mongo_service.count_documents("activity_logs"),
            "ml_runs": mongo_service.count_documents("ml_runs"),
            "pipeline_runs": mongo_service.count_documents("pipeline_runs"),
            "satellite_data": mongo_service.count_documents("satellite_data"),
            "sensor_data": mongo_service.count_documents("sensor_data"),
            "weather_data": mongo_service.count_documents("weather_data"),
            "farms_snapshots": mongo_service.count_documents("farms_snapshots"),
        },
    }
