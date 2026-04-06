from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel

from app.schemas.report import ReportRead


class AnalysisRunRequest(BaseModel):
    farm_id: str
    report_date: date | None = None


class CropRecommendationRead(BaseModel):
    crop: str
    score: float


class FertilizerPlanRead(BaseModel):
    nitrogen_kg_ha: float
    phosphorus_kg_ha: float
    potassium_kg_ha: float
    fertilizer_blend: str


class PredictionSummaryRead(BaseModel):
    model_version: str
    model_source: str
    health_score: int
    health_status: str
    health_status_probabilities: dict[str, float]
    disease_risk: str
    disease_risk_probabilities: dict[str, float]
    pest_risk: str
    pest_risk_probabilities: dict[str, float]
    weather_risk: str
    weather_risk_probabilities: dict[str, float]
    irrigation_need_mm: float
    fertilizer_plan: FertilizerPlanRead
    recommended_crops: list[CropRecommendationRead]
    features_used: dict[str, float]
    missing_inputs: list[str] = []
    raw_inputs: dict[str, Any]


class AnalysisRunResponse(BaseModel):
    report: ReportRead
    health_score: int
    latest_sensor_data: dict[str, Any] | None = None
    latest_weather_data: dict[str, Any] | None = None
    latest_satellite_data: dict[str, Any] | None = None
    ml_run: dict[str, Any] | None = None
    prediction_summary: PredictionSummaryRead


class CropImageDescriptors(BaseModel):
    green_ratio: float
    yellow_ratio: float
    brown_ratio: float
    spot_ratio: float
    canopy_density: float
    brightness: float
    texture_score: float


class CropImageAnalysisRequest(BaseModel):
    farm_id: str
    crop_type: str | None = None
    growth_stage: str | None = None
    descriptors: CropImageDescriptors


class CropImageAnalysisResponse(BaseModel):
    model_version: str
    crop_type: str | None = None
    growth_stage: str | None = None
    primary_label: str
    confidence: float
    class_probabilities: dict[str, float]
    disease_risk: str
    stress_level: str
    descriptors: dict[str, float]
    advisory: str
    ml_run: dict[str, Any] | None = None


class ModelCatalogResponse(BaseModel):
    model_version: str
    generated_at: str
    artifact_path: str
    telemetry_feature_names: list[str]
    vision_feature_names: list[str]
    trained_models: list[str]
