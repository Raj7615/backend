from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.analysis import CropImageDescriptors, PredictionSummaryRead
from app.schemas.report import ReportRead
from app.schemas.telemetry import SatelliteDataCreate, SensorDataCreate, WeatherDataCreate


class PipelineCatalogItem(BaseModel):
    pipeline_name: str
    category: str
    description: str
    input_mode: str
    side_effects: list[str]


class PipelineRunStepRead(BaseModel):
    name: str
    status: str
    summary: dict[str, Any] | None = None


class PipelineRunRead(BaseModel):
    run_id: str
    pipeline_name: str
    status: str
    farm_id: str | None = None
    initiated_by: str
    started_at: datetime
    finished_at: datetime | None = None
    input_summary: dict[str, Any]
    output_summary: dict[str, Any] | None = None
    steps: list[PipelineRunStepRead]


class TelemetryFusionRequest(BaseModel):
    farm_id: str
    use_latest: bool = True
    sensor_data: SensorDataCreate | None = None
    weather_data: WeatherDataCreate | None = None
    satellite_data: SatelliteDataCreate | None = None


class TelemetryFusionResponse(BaseModel):
    farm_id: str
    source_map: dict[str, str]
    latest_sensor_data: dict[str, Any] | None = None
    latest_weather_data: dict[str, Any] | None = None
    latest_satellite_data: dict[str, Any] | None = None
    features: dict[str, float]
    prediction_summary: PredictionSummaryRead
    pipeline_run: PipelineRunRead


class CropImagePipelinePayload(BaseModel):
    crop_type: str | None = None
    growth_stage: str | None = None
    descriptors: CropImageDescriptors


class FullReportPipelineRequest(BaseModel):
    farm_id: str
    report_date: date | None = None
    use_latest: bool = True
    sensor_data: SensorDataCreate | None = None
    weather_data: WeatherDataCreate | None = None
    satellite_data: SatelliteDataCreate | None = None
    crop_image: CropImagePipelinePayload | None = None


class FullReportPipelineResponse(BaseModel):
    pipeline_run: PipelineRunRead
    report: ReportRead
    prediction_summary: PredictionSummaryRead
    latest_sensor_data: dict[str, Any] | None = None
    latest_weather_data: dict[str, Any] | None = None
    latest_satellite_data: dict[str, Any] | None = None
    crop_image_analysis: dict[str, Any] | None = None


class TrainModelsPipelineRequest(BaseModel):
    force_retrain: bool = Field(default=True)


class TrainModelsPipelineResponse(BaseModel):
    pipeline_run: PipelineRunRead
    models: dict[str, Any]
