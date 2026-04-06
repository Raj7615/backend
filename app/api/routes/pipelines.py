from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUser, DbSession, ensure_farm_access, ensure_farm_write_access
from app.schemas.pipeline import (
    FullReportPipelineRequest,
    FullReportPipelineResponse,
    PipelineCatalogItem,
    PipelineRunRead,
    TelemetryFusionRequest,
    TelemetryFusionResponse,
    TrainModelsPipelineRequest,
    TrainModelsPipelineResponse,
)
from app.schemas.report import ReportRead
from app.services.pipeline_service import pipeline_service


router = APIRouter(prefix="/pipelines", tags=["pipelines"])


@router.get("/catalog", response_model=list[PipelineCatalogItem])
def get_pipeline_catalog(_: DbSession, __: CurrentUser) -> list[PipelineCatalogItem]:
    return [PipelineCatalogItem(**item) for item in pipeline_service.list_catalog()]


@router.post("/fusion", response_model=TelemetryFusionResponse)
def run_fusion_pipeline(payload: TelemetryFusionRequest, db: DbSession, user: CurrentUser) -> TelemetryFusionResponse:
    ensure_farm_access(db, payload.farm_id, user.id)
    result = pipeline_service.run_fusion_pipeline(db, user, payload)
    return TelemetryFusionResponse(**result)


@router.post("/full-report", response_model=FullReportPipelineResponse)
def run_full_report_pipeline(payload: FullReportPipelineRequest, db: DbSession, user: CurrentUser) -> FullReportPipelineResponse:
    ensure_farm_write_access(db, payload.farm_id, user.id)
    result = pipeline_service.run_full_report_pipeline(db, user, payload)
    return FullReportPipelineResponse(
        pipeline_run=PipelineRunRead(**result["pipeline_run"]),
        report=ReportRead.model_validate(result["report"]),
        prediction_summary=result["prediction_summary"],
        latest_sensor_data=result["latest_sensor_data"],
        latest_weather_data=result["latest_weather_data"],
        latest_satellite_data=result["latest_satellite_data"],
        crop_image_analysis=result["crop_image_analysis"],
    )


@router.post("/train-models", response_model=TrainModelsPipelineResponse)
def run_model_training_pipeline(payload: TrainModelsPipelineRequest, _: DbSession, user: CurrentUser) -> TrainModelsPipelineResponse:
    result = pipeline_service.run_model_training_pipeline(user, payload)
    return TrainModelsPipelineResponse(
        pipeline_run=PipelineRunRead(**result["pipeline_run"]),
        models=result["models"],
    )


@router.get("/runs", response_model=list[PipelineRunRead])
def list_pipeline_runs(
    db: DbSession,
    user: CurrentUser,
    farm_id: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[PipelineRunRead]:
    if farm_id:
        ensure_farm_access(db, farm_id, user.id)
    runs = pipeline_service.list_runs(user=user, farm_id=farm_id, limit=limit)
    return [PipelineRunRead(**item) for item in runs]


@router.get("/runs/{run_id}", response_model=PipelineRunRead)
def get_pipeline_run(run_id: str, db: DbSession, user: CurrentUser) -> PipelineRunRead:
    run = pipeline_service.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pipeline run not found")
    if run.get("farm_id"):
        ensure_farm_access(db, run["farm_id"], user.id)
    elif run.get("initiated_by") != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Pipeline run access denied")
    return PipelineRunRead(**run)
