from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.ml.service import model_service
from app.models import Farm, Insight, InsightSeverity, Report, User
from app.schemas.analysis import AnalysisRunRequest, CropImageAnalysisRequest
from app.services.mongo_service import mongo_service


def _severity_from_label(label: str) -> InsightSeverity:
    normalized = label.lower()
    if normalized in {"high", "critical", "fungal_risk", "pest_damage"}:
        return InsightSeverity.HIGH
    if normalized in {"moderate", "medium", "watch", "stressed", "nitrogen_deficiency", "water_stress"}:
        return InsightSeverity.MEDIUM
    return InsightSeverity.LOW


def _serialize_float(value: object) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _build_insights(prediction: dict, raw_inputs: dict) -> list[dict]:
    ndvi = _serialize_float(raw_inputs.get("ndvi"))
    soil_moisture = _serialize_float(raw_inputs.get("soil_moisture"))
    temperature = _serialize_float(raw_inputs.get("temperature"))
    humidity = _serialize_float(raw_inputs.get("humidity"))
    fertilizer_plan = prediction["fertilizer_plan"]
    crop_choices = prediction["recommended_crops"]
    missing_inputs = prediction["missing_inputs"]

    insights = [
        {
            "category": "satellite",
            "message": (
                f"NDVI is {ndvi:.2f}, and the crop health model marks the farm as {prediction['health_status']}."
                if ndvi is not None
                else f"Satellite NDVI was unavailable, so the model estimated health using the remaining telemetry and marked the farm as {prediction['health_status']}."
            ),
            "severity": _severity_from_label(prediction["health_status"]),
        },
        {
            "category": "irrigation",
            "message": (
                f"Soil moisture is {soil_moisture:.1f}% and irrigation demand is predicted at {prediction['irrigation_need_mm']:.1f} mm over the next cycle."
                if soil_moisture is not None
                else f"Irrigation demand is predicted at {prediction['irrigation_need_mm']:.1f} mm based on weather and vegetation conditions."
            ),
            "severity": _severity_from_label("high" if prediction["irrigation_need_mm"] >= 25 else ("moderate" if prediction["irrigation_need_mm"] >= 10 else "low")),
        },
        {
            "category": "disease",
            "message": (
                f"Disease risk is {prediction['disease_risk']} and pest risk is {prediction['pest_risk']}."
                + (
                    f" Temperature is {temperature:.1f} C and humidity is {humidity:.1f}%."
                    if temperature is not None and humidity is not None
                    else ""
                )
            ),
            "severity": _severity_from_label(prediction["disease_risk"]),
        },
        {
            "category": "weather",
            "message": f"Weather impact risk is {prediction['weather_risk']}. Protect the crop if extreme rain, wind, or heat is expected.",
            "severity": _severity_from_label(prediction["weather_risk"]),
        },
        {
            "category": "fertilizer",
            "message": (
                f"Recommended nutrient dose is {fertilizer_plan['fertilizer_blend']} "
                f"({fertilizer_plan['nitrogen_kg_ha']:.1f}-{fertilizer_plan['phosphorus_kg_ha']:.1f}-{fertilizer_plan['potassium_kg_ha']:.1f} kg/ha)."
            ),
            "severity": _severity_from_label(
                "high"
                if max(
                    fertilizer_plan["nitrogen_kg_ha"],
                    fertilizer_plan["phosphorus_kg_ha"],
                    fertilizer_plan["potassium_kg_ha"],
                )
                >= 45
                else ("moderate" if max(
                    fertilizer_plan["nitrogen_kg_ha"],
                    fertilizer_plan["phosphorus_kg_ha"],
                    fertilizer_plan["potassium_kg_ha"],
                ) >= 20 else "low")
            ),
        },
        {
            "category": "crop_planning",
            "message": (
                "Top crop matches for the current farm conditions are "
                + ", ".join(item["crop"] for item in crop_choices)
                + "."
            ),
            "severity": InsightSeverity.LOW,
        },
    ]

    if missing_inputs:
        insights.append(
            {
                "category": "data_quality",
                "message": "Some model inputs were missing and were filled with baseline defaults: " + ", ".join(sorted(missing_inputs)) + ".",
                "severity": InsightSeverity.MEDIUM,
            }
        )

    return insights


def _load_farm(db: Session, farm_id: str) -> Farm:
    farm = db.scalar(select(Farm).where(Farm.id == farm_id, Farm.deleted_at.is_(None)))
    if farm is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farm not found")
    return farm


def run_analysis(db: Session, payload: AnalysisRunRequest, user: User) -> dict:
    farm = _load_farm(db, payload.farm_id)

    latest_sensor = mongo_service.latest_by_farm("sensor_data", farm.id)
    latest_weather = mongo_service.latest_by_farm("weather_data", farm.id)
    latest_satellite = mongo_service.latest_by_farm("satellite_data", farm.id)

    prediction = model_service.predict_farm(
        farm=farm,
        sensor_data=latest_sensor,
        weather_data=latest_weather,
        satellite_data=latest_satellite,
    )

    raw_inputs = prediction["raw_inputs"]
    report_date = payload.report_date or datetime.now(timezone.utc).date()
    report = Report(
        farm_id=farm.id,
        report_date=report_date,
        ndvi=_serialize_float(raw_inputs.get("ndvi")),
        soil_moisture=_serialize_float(raw_inputs.get("soil_moisture")),
        temperature=_serialize_float(raw_inputs.get("temperature")),
        health_status=prediction["health_status"],
    )
    db.add(report)
    db.flush()

    insights = _build_insights(prediction, raw_inputs)
    for item in insights:
        db.add(Insight(report_id=report.id, **item))

    db.commit()
    report = db.scalar(
        select(Report).options(selectinload(Report.insights)).where(Report.id == report.id)
    )

    created_at = datetime.now(timezone.utc)
    ml_run = mongo_service.create_ml_run(
        {
            "farm_id": farm.id,
            "workflow": "farm_health_report",
            "run_id": f"run_{uuid4().hex[:12]}",
            "output": {
                "prediction_summary": prediction,
                "insights": insights,
                "report_id": report.id,
            },
            "status": "completed",
            "created_at": created_at,
        }
    )
    mongo_service.create_farm_snapshot(
        {
            "farm_id": farm.id,
            "timestamp": created_at,
            "report_id": report.id,
            "report_date": report_date,
            "health_status": prediction["health_status"],
            "health_score": prediction["health_score"],
            "prediction_summary": prediction,
            "latest_sensor_data": latest_sensor,
            "latest_weather_data": latest_weather,
            "latest_satellite_data": latest_satellite,
        }
    )
    mongo_service.create_activity_log(
        user_id=user.id,
        action="GENERATE_REPORT",
        entity="report",
        timestamp=created_at,
        metadata={"farm_id": farm.id, "report_id": report.id, "model_version": prediction["model_version"]},
    )

    return {
        "report": report,
        "health_score": prediction["health_score"],
        "latest_sensor_data": latest_sensor,
        "latest_weather_data": latest_weather,
        "latest_satellite_data": latest_satellite,
        "ml_run": ml_run,
        "prediction_summary": prediction,
    }


def run_crop_image_analysis(db: Session, payload: CropImageAnalysisRequest, user: User) -> dict:
    farm = _load_farm(db, payload.farm_id)
    result = model_service.predict_crop_image(
        descriptors=payload.descriptors.model_dump(),
        crop_type=payload.crop_type,
        growth_stage=payload.growth_stage,
    )
    created_at = datetime.now(timezone.utc)
    ml_run = mongo_service.create_ml_run(
        {
            "farm_id": farm.id,
            "workflow": "crop_image_analysis",
            "run_id": f"vision_{uuid4().hex[:12]}",
            "output": result,
            "status": "completed",
            "created_at": created_at,
        }
    )
    mongo_service.create_activity_log(
        user_id=user.id,
        action="ANALYZE_CROP_IMAGE",
        entity="crop_image",
        timestamp=created_at,
        metadata={"farm_id": farm.id, "primary_label": result["primary_label"]},
    )
    return {**result, "ml_run": ml_run}
