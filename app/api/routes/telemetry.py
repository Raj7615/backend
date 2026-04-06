from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession, ensure_farm_access, ensure_farm_write_access
from app.schemas.telemetry import ActivityLogCreate, SatelliteDataCreate, SensorDataCreate, WeatherDataCreate
from app.services.mongo_service import mongo_service
from app.services.pipeline_service import pipeline_service


router = APIRouter(prefix="/telemetry", tags=["telemetry"])


@router.post("/sensor")
def create_sensor_data(payload: SensorDataCreate, db: DbSession, user: CurrentUser) -> dict:
    ensure_farm_write_access(db, payload.farm_id, user.id)
    return pipeline_service.run_sensor_ingestion_pipeline(user, payload)["document"]


@router.post("/weather")
def create_weather_data(payload: WeatherDataCreate, db: DbSession, user: CurrentUser) -> dict:
    ensure_farm_write_access(db, payload.farm_id, user.id)
    return pipeline_service.run_weather_ingestion_pipeline(user, payload)["document"]


@router.post("/satellite")
def create_satellite_data(payload: SatelliteDataCreate, db: DbSession, user: CurrentUser) -> dict:
    ensure_farm_write_access(db, payload.farm_id, user.id)
    return pipeline_service.run_satellite_ingestion_pipeline(user, payload)["document"]


@router.post("/activity")
def create_activity_log(payload: ActivityLogCreate, _: DbSession, __: CurrentUser) -> dict:
    return mongo_service.create_activity_log(**payload.model_dump())


@router.get("/farms/{farm_id}/latest")
def get_latest_farm_telemetry(farm_id: str, db: DbSession, user: CurrentUser) -> dict:
    ensure_farm_access(db, farm_id, user.id)
    return {
        "sensor_data": mongo_service.latest_by_farm("sensor_data", farm_id),
        "weather_data": mongo_service.latest_by_farm("weather_data", farm_id),
        "satellite_data": mongo_service.latest_by_farm("satellite_data", farm_id),
        "latest_ml_run": mongo_service.latest_by_farm("ml_runs", farm_id, sort_field="created_at"),
        "latest_pipeline_run": mongo_service.find_one("pipeline_runs", {"farm_id": farm_id}, sort_field="finished_at"),
    }
