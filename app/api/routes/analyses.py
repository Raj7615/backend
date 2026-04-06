from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession, ensure_farm_access
from app.ml.service import model_service
from app.schemas.analysis import (
    AnalysisRunRequest,
    AnalysisRunResponse,
    CropImageAnalysisRequest,
    CropImageAnalysisResponse,
    ModelCatalogResponse,
)
from app.schemas.report import ReportRead
from app.services.analysis_service import run_analysis, run_crop_image_analysis


router = APIRouter(prefix="/analyses", tags=["analyses"])


@router.post("/run", response_model=AnalysisRunResponse)
def create_analysis(payload: AnalysisRunRequest, db: DbSession, user: CurrentUser) -> AnalysisRunResponse:
    ensure_farm_access(db, payload.farm_id, user.id)
    result = run_analysis(db, payload, user)
    return AnalysisRunResponse(
        report=ReportRead.model_validate(result["report"]),
        health_score=result["health_score"],
        latest_sensor_data=result["latest_sensor_data"],
        latest_weather_data=result["latest_weather_data"],
        latest_satellite_data=result["latest_satellite_data"],
        ml_run=result["ml_run"],
        prediction_summary=result["prediction_summary"],
    )


@router.get("/models", response_model=ModelCatalogResponse)
def get_model_catalog(_: DbSession, __: CurrentUser) -> ModelCatalogResponse:
    return ModelCatalogResponse(**model_service.describe_models())


@router.post("/crop-image", response_model=CropImageAnalysisResponse)
def analyze_crop_image(payload: CropImageAnalysisRequest, db: DbSession, user: CurrentUser) -> CropImageAnalysisResponse:
    ensure_farm_access(db, payload.farm_id, user.id)
    result = run_crop_image_analysis(db, payload, user)
    return CropImageAnalysisResponse(**result)
