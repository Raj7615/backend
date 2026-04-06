from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ml.features import build_telemetry_features
from app.ml.service import model_service
from app.models import Farm, User
from app.schemas.analysis import AnalysisRunRequest, CropImageAnalysisRequest
from app.schemas.pipeline import FullReportPipelineRequest, TelemetryFusionRequest, TrainModelsPipelineRequest
from app.schemas.telemetry import SatelliteDataCreate, SensorDataCreate, WeatherDataCreate
from app.services.analysis_service import run_analysis, run_crop_image_analysis
from app.services.mongo_service import mongo_service


PIPELINE_CATALOG = [
    {
        "pipeline_name": "sensor_ingestion",
        "category": "ingestion",
        "description": "Normalizes sensor readings, computes derived soil metrics, and stores the record in MongoDB.",
        "input_mode": "sensor payload",
        "side_effects": ["writes sensor_data", "writes activity_logs", "writes pipeline_runs"],
    },
    {
        "pipeline_name": "weather_ingestion",
        "category": "ingestion",
        "description": "Normalizes weather observations, computes weather stress indicators, and stores the record in MongoDB.",
        "input_mode": "weather payload",
        "side_effects": ["writes weather_data", "writes activity_logs", "writes pipeline_runs"],
    },
    {
        "pipeline_name": "satellite_ingestion",
        "category": "ingestion",
        "description": "Normalizes satellite payloads, estimates vegetation vigor, and stores the record in MongoDB.",
        "input_mode": "satellite payload",
        "side_effects": ["writes satellite_data", "writes activity_logs", "writes pipeline_runs"],
    },
    {
        "pipeline_name": "telemetry_fusion",
        "category": "feature-engineering",
        "description": "Fuses latest sensor, weather, and satellite signals into model-ready features and predictions.",
        "input_mode": "farm id plus inline or latest telemetry",
        "side_effects": ["writes pipeline_runs"],
    },
    {
        "pipeline_name": "farm_health_analysis",
        "category": "analysis",
        "description": "Runs the ML analysis workflow that creates reports, insights, ML traces, and farm snapshots.",
        "input_mode": "farm id",
        "side_effects": ["writes reports", "writes insights", "writes ml_runs", "writes farms_snapshots", "writes activity_logs"],
    },
    {
        "pipeline_name": "crop_image_analysis",
        "category": "vision",
        "description": "Runs the crop-image descriptor classifier and stores the vision inference trace.",
        "input_mode": "farm id plus image descriptors",
        "side_effects": ["writes ml_runs", "writes activity_logs"],
    },
    {
        "pipeline_name": "full_farm_report",
        "category": "orchestration",
        "description": "Optionally ingests new telemetry, runs health analysis, and appends optional crop-image inference.",
        "input_mode": "farm id plus optional telemetry/image inputs",
        "side_effects": ["writes telemetry", "writes reports", "writes insights", "writes ml_runs", "writes pipeline_runs"],
    },
    {
        "pipeline_name": "model_training",
        "category": "mlops",
        "description": "Builds or refreshes the baseline model artifacts used by the backend.",
        "input_mode": "training request",
        "side_effects": ["writes app/ml/artifacts", "writes pipeline_runs"],
    },
]


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _safe_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _as_dict(payload: Any) -> dict[str, Any]:
    if hasattr(payload, "model_dump"):
        return payload.model_dump()
    return dict(payload)


def _with_farm_id(payload: Any, farm_id: str) -> Any:
    if payload is None:
        return None
    if hasattr(payload, "model_copy"):
        return payload.model_copy(update={"farm_id": farm_id})
    document = dict(payload)
    document["farm_id"] = farm_id
    return document


def _quality_block(document: dict[str, Any], required_fields: list[str]) -> dict[str, Any]:
    missing_fields = [field for field in required_fields if document.get(field) is None]
    return {
        "normalized_at": _now_utc(),
        "missing_fields": missing_fields,
        "fields_present": len(required_fields) - len(missing_fields),
        "completeness_score": round((len(required_fields) - len(missing_fields)) / max(len(required_fields), 1), 4),
    }


def normalize_sensor_document(payload: SensorDataCreate | dict[str, Any]) -> dict[str, Any]:
    document = _as_dict(payload)
    extra_data = dict(document.get("extra_data") or {})
    soil_moisture = _safe_float(document.get("soil_moisture"))
    temperature = _safe_float(document.get("temperature"))
    humidity = _safe_float(document.get("humidity"))

    if soil_moisture is not None:
        soil_moisture = _clamp(soil_moisture, 0.0, 100.0)
    if humidity is not None:
        humidity = _clamp(humidity, 0.0, 100.0)

    dryness_index = None if soil_moisture is None else round(100.0 - soil_moisture, 2)
    heat_index = None
    if temperature is not None and humidity is not None:
        heat_index = round(temperature + (humidity / 100.0) * 4.5, 2)

    document["soil_moisture"] = soil_moisture
    document["temperature"] = temperature
    document["humidity"] = humidity
    document["extra_data"] = extra_data
    document["quality"] = _quality_block(document, ["soil_moisture", "temperature", "humidity"])
    document["derived_metrics"] = {
        "dryness_index": dryness_index,
        "heat_index_c": heat_index,
        "sensor_health": "good" if document["quality"]["completeness_score"] >= 0.67 else "partial",
    }
    return document


def normalize_weather_document(payload: WeatherDataCreate | dict[str, Any]) -> dict[str, Any]:
    document = _as_dict(payload)
    temperature = _safe_float(document.get("temperature"))
    humidity = _safe_float(document.get("humidity"))
    rainfall_mm = _safe_float(document.get("rainfall_mm"))
    wind_speed_kph = _safe_float(document.get("wind_speed_kph"))
    condition = str(document.get("condition") or "").strip().lower() or None

    if humidity is not None:
        humidity = _clamp(humidity, 0.0, 100.0)
    if rainfall_mm is not None:
        rainfall_mm = max(0.0, rainfall_mm)
    if wind_speed_kph is not None:
        wind_speed_kph = max(0.0, wind_speed_kph)

    evaporation_risk = None
    if temperature is not None:
        evaporation_risk = round(max(0.0, temperature - 26.0) * 0.8 + max(0.0, 50.0 - (humidity or 50.0)) * 0.12, 2)

    storm_risk = "high" if condition and any(token in condition for token in ["storm", "thunder", "hail"]) else (
        "moderate" if (wind_speed_kph or 0.0) >= 22.0 or (rainfall_mm or 0.0) >= 20.0 else "low"
    )

    document["temperature"] = temperature
    document["humidity"] = humidity
    document["rainfall_mm"] = rainfall_mm
    document["wind_speed_kph"] = wind_speed_kph
    document["condition"] = condition
    document["quality"] = _quality_block(document, ["temperature", "humidity", "rainfall_mm", "wind_speed_kph"])
    document["derived_metrics"] = {
        "evaporation_risk": evaporation_risk,
        "storm_risk": storm_risk,
        "humidity_band": (
            "high" if humidity is not None and humidity >= 80.0 else
            "low" if humidity is not None and humidity <= 35.0 else
            "normal"
        ),
    }
    return document


def normalize_satellite_document(payload: SatelliteDataCreate | dict[str, Any]) -> dict[str, Any]:
    document = _as_dict(payload)
    bands = dict(document.get("bands") or {})
    ndvi = _safe_float(document.get("ndvi"))
    nir = _safe_float(bands.get("nir"))
    red = _safe_float(bands.get("red"))
    if ndvi is None and nir is not None and red is not None and (nir + red) != 0:
        ndvi = (nir - red) / (nir + red)
    if ndvi is not None:
        ndvi = _clamp(ndvi, 0.0, 1.0)

    vigor = (
        "high" if ndvi is not None and ndvi >= 0.68 else
        "moderate" if ndvi is not None and ndvi >= 0.5 else
        "low"
    )
    hotspot_score = None if ndvi is None else round(max(0.0, 0.62 - ndvi) * 100.0, 2)

    document["ndvi"] = ndvi
    document["bands"] = bands
    document["quality"] = _quality_block(document, ["ndvi"])
    document["derived_metrics"] = {
        "vegetation_vigor": vigor,
        "stress_hotspot_score": hotspot_score,
    }
    return document


def build_fusion_preview(
    *,
    farm: Any,
    sensor_data: dict[str, Any] | None,
    weather_data: dict[str, Any] | None,
    satellite_data: dict[str, Any] | None,
) -> dict[str, Any]:
    prediction = model_service.predict_farm(
        farm=farm,
        sensor_data=sensor_data,
        weather_data=weather_data,
        satellite_data=satellite_data,
    )
    feature_bundle = build_telemetry_features(
        farm=farm,
        sensor_data=sensor_data,
        weather_data=weather_data,
        satellite_data=satellite_data,
    )
    return {
        "features": feature_bundle.features,
        "prediction_summary": prediction,
    }


class PipelineService:
    def list_catalog(self) -> list[dict[str, Any]]:
        return PIPELINE_CATALOG

    def _load_farm(self, db: Session, farm_id: str) -> Farm:
        farm = db.scalar(select(Farm).where(Farm.id == farm_id, Farm.deleted_at.is_(None)))
        if farm is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found")
        return farm

    def _record_pipeline_run(
        self,
        *,
        pipeline_name: str,
        user_id: str,
        farm_id: str | None,
        input_summary: dict[str, Any],
        output_summary: dict[str, Any] | None,
        steps: list[dict[str, Any]],
        status_label: str = "completed",
    ) -> dict[str, Any]:
        started_at = _now_utc()
        document = {
            "run_id": f"pipe_{uuid4().hex[:12]}",
            "pipeline_name": pipeline_name,
            "status": status_label,
            "farm_id": farm_id,
            "initiated_by": user_id,
            "started_at": started_at,
            "finished_at": _now_utc(),
            "input_summary": input_summary,
            "output_summary": output_summary,
            "steps": steps,
        }
        return mongo_service.create_pipeline_run(document)

    def run_sensor_ingestion_pipeline(self, user: User, payload: SensorDataCreate | dict[str, Any]) -> dict[str, Any]:
        document = normalize_sensor_document(payload)
        payload_dict = _as_dict(payload)
        stored = mongo_service.create_sensor_data(document)
        mongo_service.create_activity_log(
            user_id=user.id,
            action="INGEST_SENSOR_DATA",
            entity="sensor_data",
            timestamp=_now_utc(),
            metadata={"farm_id": payload_dict["farm_id"]},
        )
        pipeline_run = self._record_pipeline_run(
            pipeline_name="sensor_ingestion",
            user_id=user.id,
            farm_id=payload_dict["farm_id"],
            input_summary={"farm_id": payload_dict["farm_id"], "sensor_id": payload_dict["sensor_id"]},
            output_summary={
                "document_id": stored["_id"],
                "completeness_score": stored["quality"]["completeness_score"],
            },
            steps=[
                {"name": "normalize_sensor_payload", "status": "completed", "summary": stored["quality"]},
                {"name": "persist_sensor_record", "status": "completed", "summary": {"document_id": stored["_id"]}},
            ],
        )
        return {"document": stored, "pipeline_run": pipeline_run}

    def run_weather_ingestion_pipeline(self, user: User, payload: WeatherDataCreate | dict[str, Any]) -> dict[str, Any]:
        document = normalize_weather_document(payload)
        payload_dict = _as_dict(payload)
        stored = mongo_service.create_weather_data(document)
        mongo_service.create_activity_log(
            user_id=user.id,
            action="INGEST_WEATHER_DATA",
            entity="weather_data",
            timestamp=_now_utc(),
            metadata={"farm_id": payload_dict["farm_id"]},
        )
        pipeline_run = self._record_pipeline_run(
            pipeline_name="weather_ingestion",
            user_id=user.id,
            farm_id=payload_dict["farm_id"],
            input_summary={"farm_id": payload_dict["farm_id"], "source": payload_dict["source"]},
            output_summary={
                "document_id": stored["_id"],
                "storm_risk": stored["derived_metrics"]["storm_risk"],
            },
            steps=[
                {"name": "normalize_weather_payload", "status": "completed", "summary": stored["quality"]},
                {"name": "persist_weather_record", "status": "completed", "summary": {"document_id": stored["_id"]}},
            ],
        )
        return {"document": stored, "pipeline_run": pipeline_run}

    def run_satellite_ingestion_pipeline(self, user: User, payload: SatelliteDataCreate | dict[str, Any]) -> dict[str, Any]:
        document = normalize_satellite_document(payload)
        payload_dict = _as_dict(payload)
        stored = mongo_service.create_satellite_data(document)
        mongo_service.create_activity_log(
            user_id=user.id,
            action="INGEST_SATELLITE_DATA",
            entity="satellite_data",
            timestamp=_now_utc(),
            metadata={"farm_id": payload_dict["farm_id"]},
        )
        pipeline_run = self._record_pipeline_run(
            pipeline_name="satellite_ingestion",
            user_id=user.id,
            farm_id=payload_dict["farm_id"],
            input_summary={"farm_id": payload_dict["farm_id"], "source": payload_dict["source"]},
            output_summary={
                "document_id": stored["_id"],
                "ndvi": stored.get("ndvi"),
                "vegetation_vigor": stored["derived_metrics"]["vegetation_vigor"],
            },
            steps=[
                {"name": "normalize_satellite_payload", "status": "completed", "summary": stored["quality"]},
                {"name": "persist_satellite_record", "status": "completed", "summary": {"document_id": stored["_id"]}},
            ],
        )
        return {"document": stored, "pipeline_run": pipeline_run}

    def run_fusion_pipeline(self, db: Session, user: User, payload: TelemetryFusionRequest) -> dict[str, Any]:
        farm = self._load_farm(db, payload.farm_id)
        latest_sensor = mongo_service.latest_by_farm("sensor_data", payload.farm_id) if payload.use_latest else None
        latest_weather = mongo_service.latest_by_farm("weather_data", payload.farm_id) if payload.use_latest else None
        latest_satellite = mongo_service.latest_by_farm("satellite_data", payload.farm_id) if payload.use_latest else None

        sensor_payload = _with_farm_id(payload.sensor_data, payload.farm_id)
        weather_payload = _with_farm_id(payload.weather_data, payload.farm_id)
        satellite_payload = _with_farm_id(payload.satellite_data, payload.farm_id)

        sensor_data = normalize_sensor_document(sensor_payload) if sensor_payload else latest_sensor
        weather_data = normalize_weather_document(weather_payload) if weather_payload else latest_weather
        satellite_data = normalize_satellite_document(satellite_payload) if satellite_payload else latest_satellite

        source_map = {
            "sensor_data": "inline" if payload.sensor_data else ("latest" if latest_sensor else "missing"),
            "weather_data": "inline" if payload.weather_data else ("latest" if latest_weather else "missing"),
            "satellite_data": "inline" if payload.satellite_data else ("latest" if latest_satellite else "missing"),
        }
        preview = build_fusion_preview(
            farm=farm,
            sensor_data=sensor_data,
            weather_data=weather_data,
            satellite_data=satellite_data,
        )
        pipeline_run = self._record_pipeline_run(
            pipeline_name="telemetry_fusion",
            user_id=user.id,
            farm_id=payload.farm_id,
            input_summary={"farm_id": payload.farm_id, "source_map": source_map, "use_latest": payload.use_latest},
            output_summary={
                "health_score": preview["prediction_summary"]["health_score"],
                "health_status": preview["prediction_summary"]["health_status"],
                "missing_inputs": preview["prediction_summary"]["missing_inputs"],
            },
            steps=[
                {"name": "resolve_inputs", "status": "completed", "summary": source_map},
                {"name": "engineer_features", "status": "completed", "summary": {"feature_count": len(preview["features"])}},
                {"name": "run_predictions", "status": "completed", "summary": {"health_score": preview["prediction_summary"]["health_score"]}},
            ],
        )
        return {
            "farm_id": payload.farm_id,
            "source_map": source_map,
            "latest_sensor_data": sensor_data,
            "latest_weather_data": weather_data,
            "latest_satellite_data": satellite_data,
            "features": preview["features"],
            "prediction_summary": preview["prediction_summary"],
            "pipeline_run": pipeline_run,
        }

    def run_full_report_pipeline(self, db: Session, user: User, payload: FullReportPipelineRequest) -> dict[str, Any]:
        self._load_farm(db, payload.farm_id)
        child_runs: list[str] = []
        steps: list[dict[str, Any]] = []

        sensor_payload = _with_farm_id(payload.sensor_data, payload.farm_id)
        weather_payload = _with_farm_id(payload.weather_data, payload.farm_id)
        satellite_payload = _with_farm_id(payload.satellite_data, payload.farm_id)

        if not payload.use_latest and not all([sensor_payload, weather_payload, satellite_payload]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="When use_latest is false, sensor_data, weather_data, and satellite_data must all be provided.",
            )

        if sensor_payload is not None:
            sensor_result = self.run_sensor_ingestion_pipeline(user, sensor_payload)
            child_runs.append(sensor_result["pipeline_run"]["run_id"])
            steps.append({"name": "sensor_ingestion", "status": "completed", "summary": {"run_id": sensor_result["pipeline_run"]["run_id"]}})
        if weather_payload is not None:
            weather_result = self.run_weather_ingestion_pipeline(user, weather_payload)
            child_runs.append(weather_result["pipeline_run"]["run_id"])
            steps.append({"name": "weather_ingestion", "status": "completed", "summary": {"run_id": weather_result["pipeline_run"]["run_id"]}})
        if satellite_payload is not None:
            satellite_result = self.run_satellite_ingestion_pipeline(user, satellite_payload)
            child_runs.append(satellite_result["pipeline_run"]["run_id"])
            steps.append({"name": "satellite_ingestion", "status": "completed", "summary": {"run_id": satellite_result["pipeline_run"]["run_id"]}})

        analysis_result = run_analysis(
            db,
            AnalysisRunRequest(farm_id=payload.farm_id, report_date=payload.report_date),
            user,
        )
        steps.append(
            {
                "name": "farm_health_analysis",
                "status": "completed",
                "summary": {"report_id": analysis_result["report"].id, "health_score": analysis_result["health_score"]},
            }
        )

        crop_image_analysis = None
        if payload.crop_image is not None:
            crop_image_analysis = run_crop_image_analysis(
                db,
                CropImageAnalysisRequest(
                    farm_id=payload.farm_id,
                    crop_type=payload.crop_image.crop_type,
                    growth_stage=payload.crop_image.growth_stage,
                    descriptors=payload.crop_image.descriptors,
                ),
                user,
            )
            steps.append(
                {
                    "name": "crop_image_analysis",
                    "status": "completed",
                    "summary": {"primary_label": crop_image_analysis["primary_label"]},
                }
            )

        pipeline_run = self._record_pipeline_run(
            pipeline_name="full_farm_report",
            user_id=user.id,
            farm_id=payload.farm_id,
            input_summary={
                "farm_id": payload.farm_id,
                "use_latest": payload.use_latest,
                "inline_inputs": {
                    "sensor_data": sensor_payload is not None,
                    "weather_data": weather_payload is not None,
                    "satellite_data": satellite_payload is not None,
                    "crop_image": payload.crop_image is not None,
                },
                "child_runs": child_runs,
            },
            output_summary={
                "report_id": analysis_result["report"].id,
                "health_status": analysis_result["prediction_summary"]["health_status"],
                "health_score": analysis_result["prediction_summary"]["health_score"],
                "crop_image_label": None if crop_image_analysis is None else crop_image_analysis["primary_label"],
            },
            steps=steps,
        )
        return {
            "pipeline_run": pipeline_run,
            "report": analysis_result["report"],
            "prediction_summary": analysis_result["prediction_summary"],
            "latest_sensor_data": analysis_result["latest_sensor_data"],
            "latest_weather_data": analysis_result["latest_weather_data"],
            "latest_satellite_data": analysis_result["latest_satellite_data"],
            "crop_image_analysis": crop_image_analysis,
        }

    def run_model_training_pipeline(self, user: User, payload: TrainModelsPipelineRequest) -> dict[str, Any]:
        models = model_service.retrain_models() if payload.force_retrain else model_service.describe_models()
        pipeline_run = self._record_pipeline_run(
            pipeline_name="model_training",
            user_id=user.id,
            farm_id=None,
            input_summary={"force_retrain": payload.force_retrain},
            output_summary=models,
            steps=[
                {"name": "build_artifacts", "status": "completed", "summary": {"artifact_path": models["artifact_path"]}},
            ],
        )
        return {"pipeline_run": pipeline_run, "models": models}

    def list_runs(self, *, user: User, farm_id: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        filters = {"farm_id": farm_id} if farm_id else {"initiated_by": user.id}
        return mongo_service.list_documents("pipeline_runs", filters=filters, limit=limit, sort_field="finished_at")

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        return mongo_service.find_one("pipeline_runs", {"run_id": run_id})


pipeline_service = PipelineService()
