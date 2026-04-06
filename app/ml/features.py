from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from app.ml.constants import DEFAULT_FEATURE_VALUES, TELEMETRY_FEATURE_NAMES, VISION_FEATURE_NAMES


@dataclass
class TelemetryFeatureBundle:
    features: dict[str, float]
    missing_inputs: list[str]
    raw_inputs: dict[str, float | None | str]

    def vector(self) -> list[float]:
        return [self.features[name] for name in TELEMETRY_FEATURE_NAMES]


def _safe_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _normalize_ratio(value: float | None, *, fallback: float) -> float:
    if value is None:
        return fallback
    return max(0.0, min(1.0, value))


def _pick_extra(extra_data: dict[str, Any] | None, *keys: str) -> Any:
    if not extra_data:
        return None
    for key in keys:
        if key in extra_data and extra_data[key] is not None:
            return extra_data[key]
    npk = extra_data.get("npk")
    if isinstance(npk, dict):
        aliases = {
            "nitrogen_ppm": ("n", "nitrogen"),
            "phosphorus_ppm": ("p", "phosphorus"),
            "potassium_ppm": ("k", "potassium"),
        }
        if keys:
            first_key = keys[0]
            for alias in aliases.get(first_key, ()):
                if alias in npk and npk[alias] is not None:
                    return npk[alias]
    return None


def _condition_risk(condition: str | None) -> float:
    if not condition:
        return DEFAULT_FEATURE_VALUES["condition_risk"]
    normalized = condition.strip().lower()
    if any(token in normalized for token in ("storm", "thunder", "hail", "cyclone")):
        return 1.0
    if any(token in normalized for token in ("heavy rain", "rain", "showers")):
        return 0.75
    if any(token in normalized for token in ("mist", "fog", "cloud")):
        return 0.45
    if any(token in normalized for token in ("heat", "hot")):
        return 0.7
    return 0.15


def _distance_penalty(value: float, lower: float, upper: float) -> float:
    if lower <= value <= upper:
        return 0.0
    if value < lower:
        return lower - value
    return value - upper


def build_telemetry_features(
    *,
    farm: Any | None,
    sensor_data: dict[str, Any] | None,
    weather_data: dict[str, Any] | None,
    satellite_data: dict[str, Any] | None,
) -> TelemetryFeatureBundle:
    sensor = sensor_data or {}
    weather = weather_data or {}
    satellite = satellite_data or {}
    sensor_extra = sensor.get("extra_data") or {}
    weather_extra = weather.get("extra_data") or {}
    satellite_bands = satellite.get("bands") or {}

    raw_ndvi = _safe_float(satellite.get("ndvi"))
    if raw_ndvi is None:
        nir = _safe_float(satellite_bands.get("nir"))
        red = _safe_float(satellite_bands.get("red"))
        if nir is not None and red is not None and (nir + red) != 0:
            raw_ndvi = (nir - red) / (nir + red)

    sensor_temperature = _safe_float(sensor.get("temperature"))
    sensor_humidity = _safe_float(sensor.get("humidity"))

    raw_inputs: dict[str, float | None | str] = {
        "ndvi": raw_ndvi,
        "soil_moisture": _safe_float(sensor.get("soil_moisture")),
        "temperature": sensor_temperature if sensor_temperature is not None else _safe_float(weather.get("temperature")),
        "humidity": sensor_humidity if sensor_humidity is not None else _safe_float(weather.get("humidity")),
        "rainfall_mm": _safe_float(weather.get("rainfall_mm")),
        "wind_speed_kph": _safe_float(weather.get("wind_speed_kph")),
        "soil_ph": _safe_float(_pick_extra(sensor_extra, "soil_ph", "ph")),
        "nitrogen_ppm": _safe_float(_pick_extra(sensor_extra, "nitrogen_ppm", "nitrogen", "n")),
        "phosphorus_ppm": _safe_float(_pick_extra(sensor_extra, "phosphorus_ppm", "phosphorus", "p")),
        "potassium_ppm": _safe_float(_pick_extra(sensor_extra, "potassium_ppm", "potassium", "k")),
        "organic_carbon_pct": _safe_float(
            _pick_extra(sensor_extra, "organic_carbon_pct", "organic_carbon", "organic_carbon_percent")
        ),
        "area_sq_m": _safe_float(getattr(farm, "area_sq_m", None)),
        "crop_type": _as_text(
            _pick_extra(sensor_extra, "crop_type", "crop_name")
            or _pick_extra(weather_extra, "crop_type", "crop_name")
        ),
        "condition": _as_text(weather.get("condition")),
    }

    missing_inputs = [
        name
        for name, value in raw_inputs.items()
        if name not in {"crop_type", "condition"} and value is None
    ]

    features: dict[str, float] = {}
    for key, fallback in DEFAULT_FEATURE_VALUES.items():
        value = raw_inputs.get(key)
        features[key] = fallback if value is None else float(value)

    features["ndvi"] = max(0.0, min(1.0, features["ndvi"]))
    features["humidity"] = max(0.0, min(100.0, features["humidity"]))
    features["soil_moisture"] = max(0.0, min(100.0, features["soil_moisture"]))
    features["rainfall_mm"] = max(0.0, features["rainfall_mm"])
    features["wind_speed_kph"] = max(0.0, features["wind_speed_kph"])
    features["organic_carbon_pct"] = max(0.0, features["organic_carbon_pct"])
    features["area_sq_m_log"] = math.log1p(max(features["area_sq_m"], 1.0))
    features["moisture_deficit"] = max(0.0, 42.0 - features["soil_moisture"])
    features["temperature_stress"] = abs(features["temperature"] - 28.0)
    features["disease_pressure"] = (
        max(0.0, features["humidity"] - 72.0) * 0.45
        + max(0.0, 0.62 - features["ndvi"]) * 90.0
        + max(0.0, 14.0 - features["wind_speed_kph"]) * 0.35
    )
    features["nutrient_gap"] = (
        max(0.0, 70.0 - features["nitrogen_ppm"]) * 0.55
        + max(0.0, 42.0 - features["phosphorus_ppm"]) * 0.7
        + max(0.0, 55.0 - features["potassium_ppm"]) * 0.5
        + _distance_penalty(features["soil_ph"], 6.0, 7.4) * 12.0
        + max(0.0, 1.1 - features["organic_carbon_pct"]) * 14.0
    )
    features["rainfall_stress"] = max(0.0, 3.0 - features["rainfall_mm"]) + max(0.0, features["rainfall_mm"] - 28.0)
    features["wind_stress"] = max(0.0, features["wind_speed_kph"] - 24.0)
    features["condition_risk"] = _condition_risk(raw_inputs["condition"] if isinstance(raw_inputs["condition"], str) else None)

    return TelemetryFeatureBundle(
        features={name: float(features[name]) for name in TELEMETRY_FEATURE_NAMES},
        missing_inputs=missing_inputs,
        raw_inputs=raw_inputs,
    )


def build_vision_features(descriptors: dict[str, Any]) -> dict[str, float]:
    fallbacks = {
        "green_ratio": 0.55,
        "yellow_ratio": 0.12,
        "brown_ratio": 0.08,
        "spot_ratio": 0.05,
        "canopy_density": 0.62,
        "brightness": 0.58,
        "texture_score": 0.48,
    }
    features: dict[str, float] = {}
    for name in VISION_FEATURE_NAMES:
        value = _safe_float(descriptors.get(name))
        features[name] = _normalize_ratio(value, fallback=fallbacks[name])
    return features
