from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class SensorDataCreate(BaseModel):
    farm_id: str
    sensor_id: str
    timestamp: datetime
    soil_moisture: float | None = None
    temperature: float | None = None
    humidity: float | None = None
    extra_data: dict[str, Any] | None = None


class WeatherDataCreate(BaseModel):
    farm_id: str
    timestamp: datetime
    source: str = "weather-api"
    temperature: float | None = None
    humidity: float | None = None
    rainfall_mm: float | None = None
    wind_speed_kph: float | None = None
    condition: str | None = None
    extra_data: dict[str, Any] | None = None


class SatelliteDataCreate(BaseModel):
    farm_id: str
    timestamp: datetime
    source: str = "sentinel-2"
    geo: dict[str, Any] | None = None
    bands: dict[str, Any] | None = None
    ndvi: float | None = None


class ActivityLogCreate(BaseModel):
    user_id: str
    action: str
    entity: str
    timestamp: datetime
    metadata: dict[str, Any] | None = None
