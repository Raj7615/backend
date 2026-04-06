from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models import FarmMemberRole
from app.schemas.common import ORMModel


class FarmCreate(BaseModel):
    farm_name: str
    location_name: str | None = None
    area_sq_m: float | None = None
    centroid: dict[str, Any] | None = None


class FarmRead(ORMModel):
    id: str
    user_id: str
    farm_name: str
    location_name: str | None
    area_sq_m: float | None
    centroid: str | None
    created_at: datetime
    updated_at: datetime | None
    deleted_at: datetime | None


class FarmMemberCreate(BaseModel):
    user_id: str
    role: FarmMemberRole = FarmMemberRole.VIEWER


class FarmMemberRead(ORMModel):
    id: str
    farm_id: str
    user_id: str
    role: FarmMemberRole
    created_at: datetime


class FarmBoundaryCreate(BaseModel):
    boundary: dict[str, Any] | str
    version: int | None = 1
    is_active: bool | None = True


class FarmBoundaryRead(ORMModel):
    id: str
    farm_id: str
    boundary: str
    version: int | None
    is_active: bool | None
    created_at: datetime | None
