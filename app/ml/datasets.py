from __future__ import annotations

import random
from typing import Any

from app.ml.constants import (
    CROP_LABELS,
    HEALTH_STATUS_LABELS,
    RISK_LABELS,
    TELEMETRY_FEATURE_NAMES,
    VISION_LABELS,
)


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _sample_uniform(rng: random.Random, lower: float, upper: float) -> float:
    return lower + (upper - lower) * rng.random()


def _distance_penalty(value: float, lower: float, upper: float, *, weight: float) -> float:
    if lower <= value <= upper:
        return 0.0
    if value < lower:
        return (lower - value) * weight
    return (value - upper) * weight


def _risk_label(score: float) -> str:
    if score >= 70:
        return RISK_LABELS[2]
    if score >= 40:
        return RISK_LABELS[1]
    return RISK_LABELS[0]


def _status_label(score: float) -> str:
    if score >= 80:
        return HEALTH_STATUS_LABELS[3]
    if score >= 60:
        return HEALTH_STATUS_LABELS[2]
    if score >= 40:
        return HEALTH_STATUS_LABELS[1]
    return HEALTH_STATUS_LABELS[0]


def _crop_score(crop: str, record: dict[str, float]) -> float:
    crop_windows = {
        "Rice": ((24, 34), (45, 80), (8, 30), (5.4, 7.0)),
        "Wheat": ((15, 28), (20, 45), (1, 12), (6.0, 7.7)),
        "Maize": ((18, 32), (25, 55), (4, 18), (5.8, 7.6)),
        "Soybean": ((20, 32), (25, 50), (4, 18), (6.0, 7.5)),
        "Cotton": ((24, 36), (18, 40), (1, 12), (5.8, 8.0)),
        "Millets": ((22, 38), (10, 30), (0, 10), (5.0, 8.0)),
        "Pulses": ((18, 34), (12, 35), (0, 10), (6.0, 8.0)),
    }
    temp_range, moisture_range, rainfall_range, ph_range = crop_windows[crop]
    score = 100.0
    score -= _distance_penalty(record["temperature"], *temp_range, weight=4.0)
    score -= _distance_penalty(record["soil_moisture"], *moisture_range, weight=2.2)
    score -= _distance_penalty(record["rainfall_mm"], *rainfall_range, weight=3.0)
    score -= _distance_penalty(record["soil_ph"], *ph_range, weight=15.0)
    score -= _distance_penalty(record["ndvi"], 0.48, 0.92, weight=60.0)
    return score


def build_telemetry_training_rows(*, seed: int = 20260406, size: int = 1600) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    rows: list[dict[str, Any]] = []

    for _ in range(size):
        record = {
            "ndvi": _sample_uniform(rng, 0.18, 0.92),
            "soil_moisture": _sample_uniform(rng, 8.0, 82.0),
            "temperature": _sample_uniform(rng, 10.0, 44.0),
            "humidity": _sample_uniform(rng, 18.0, 96.0),
            "rainfall_mm": max(0.0, rng.gauss(6.0, 8.0)),
            "wind_speed_kph": max(0.0, rng.gauss(12.0, 6.0)),
            "soil_ph": _sample_uniform(rng, 4.8, 8.4),
            "nitrogen_ppm": _sample_uniform(rng, 8.0, 140.0),
            "phosphorus_ppm": _sample_uniform(rng, 4.0, 90.0),
            "potassium_ppm": _sample_uniform(rng, 8.0, 130.0),
            "organic_carbon_pct": _sample_uniform(rng, 0.2, 2.8),
            "area_sq_m_log": _sample_uniform(rng, 6.8, 9.9),
            "condition_risk": _sample_uniform(rng, 0.05, 1.0),
        }
        record["moisture_deficit"] = max(0.0, 42.0 - record["soil_moisture"])
        record["temperature_stress"] = abs(record["temperature"] - 28.0)
        record["disease_pressure"] = (
            max(0.0, record["humidity"] - 72.0) * 0.45
            + max(0.0, 0.62 - record["ndvi"]) * 90.0
            + max(0.0, 14.0 - record["wind_speed_kph"]) * 0.35
        )
        record["nutrient_gap"] = (
            max(0.0, 70.0 - record["nitrogen_ppm"]) * 0.55
            + max(0.0, 42.0 - record["phosphorus_ppm"]) * 0.7
            + max(0.0, 55.0 - record["potassium_ppm"]) * 0.5
            + _distance_penalty(record["soil_ph"], 6.0, 7.4, weight=12.0)
            + max(0.0, 1.1 - record["organic_carbon_pct"]) * 14.0
        )
        record["rainfall_stress"] = max(0.0, 3.0 - record["rainfall_mm"]) + max(0.0, record["rainfall_mm"] - 28.0)
        record["wind_stress"] = max(0.0, record["wind_speed_kph"] - 24.0)

        health_score = 100.0
        health_score -= _distance_penalty(record["ndvi"], 0.58, 0.92, weight=75.0)
        health_score -= _distance_penalty(record["soil_moisture"], 28.0, 62.0, weight=1.2)
        health_score -= _distance_penalty(record["temperature"], 20.0, 34.0, weight=2.6)
        health_score -= _distance_penalty(record["humidity"], 38.0, 88.0, weight=0.45)
        health_score -= _distance_penalty(record["soil_ph"], 6.0, 7.4, weight=8.0)
        health_score -= max(0.0, 60.0 - record["nitrogen_ppm"]) * 0.25
        health_score -= max(0.0, 35.0 - record["phosphorus_ppm"]) * 0.28
        health_score -= max(0.0, 45.0 - record["potassium_ppm"]) * 0.2
        health_score -= max(0.0, 1.0 - record["organic_carbon_pct"]) * 8.0
        health_score -= record["condition_risk"] * 8.0
        health_score += rng.uniform(-4.5, 4.5)
        health_score = _clamp(health_score, 0.0, 100.0)

        disease_risk_score = (
            max(0.0, record["humidity"] - 74.0) * 1.2
            + max(0.0, 0.6 - record["ndvi"]) * 110.0
            + max(0.0, 32.0 - abs(record["temperature"] - 27.0) * 3.0)
            + record["condition_risk"] * 18.0
            + rng.uniform(-8.0, 8.0)
        )

        pest_risk_score = (
            max(0.0, record["temperature"] - 29.0) * 2.3
            + max(0.0, 65.0 - record["humidity"]) * 0.7
            + max(0.0, 10.0 - record["rainfall_mm"]) * 1.1
            + max(0.0, 0.62 - record["ndvi"]) * 90.0
            + rng.uniform(-8.0, 8.0)
        )

        weather_risk_score = (
            max(0.0, record["temperature"] - 37.0) * 6.0
            + max(0.0, 2.0 - record["rainfall_mm"]) * 4.0
            + max(0.0, record["rainfall_mm"] - 30.0) * 4.0
            + max(0.0, record["wind_speed_kph"] - 28.0) * 3.2
            + record["condition_risk"] * 25.0
            + rng.uniform(-7.0, 7.0)
        )

        irrigation_need = (
            max(0.0, 40.0 - record["soil_moisture"]) * 1.15
            + max(0.0, record["temperature"] - 27.0) * 0.95
            + max(0.0, 8.0 - record["rainfall_mm"]) * 0.8
            + max(0.0, record["wind_speed_kph"] - 12.0) * 0.3
            + rng.uniform(-2.0, 2.0)
        )
        irrigation_need = _clamp(irrigation_need, 0.0, 60.0)

        fertilizer_n = (
            max(0.0, 90.0 - record["nitrogen_ppm"]) * 0.95
            + max(0.0, 1.0 - record["organic_carbon_pct"]) * 12.0
            + rng.uniform(-3.0, 3.0)
        )
        fertilizer_p = (
            max(0.0, 55.0 - record["phosphorus_ppm"]) * 0.82
            + _distance_penalty(record["soil_ph"], 6.0, 7.3, weight=5.0)
            + rng.uniform(-2.0, 2.0)
        )
        fertilizer_k = (
            max(0.0, 65.0 - record["potassium_ppm"]) * 0.78
            + max(0.0, 32.0 - record["soil_moisture"]) * 0.12
            + rng.uniform(-2.0, 2.0)
        )

        crop_label = max(
            CROP_LABELS,
            key=lambda crop_name: _crop_score(crop_name, record) + rng.uniform(-2.0, 2.0),
        )

        rows.append(
            {
                "features": [float(record[name]) for name in TELEMETRY_FEATURE_NAMES],
                "targets": {
                    "health_score": round(health_score, 3),
                    "health_status": _status_label(health_score),
                    "disease_risk": _risk_label(disease_risk_score),
                    "pest_risk": _risk_label(pest_risk_score),
                    "weather_risk": _risk_label(weather_risk_score),
                    "irrigation_need_mm": round(irrigation_need, 3),
                    "fertilizer_n_kg_ha": round(_clamp(fertilizer_n, 0.0, 120.0), 3),
                    "fertilizer_p_kg_ha": round(_clamp(fertilizer_p, 0.0, 80.0), 3),
                    "fertilizer_k_kg_ha": round(_clamp(fertilizer_k, 0.0, 90.0), 3),
                    "crop_label": crop_label,
                },
            }
        )

    return rows


def build_vision_training_rows(*, seed: int = 20260406, size: int = 900) -> list[dict[str, Any]]:
    rng = random.Random(seed + 17)
    rows: list[dict[str, Any]] = []

    prototypes = {
        "healthy_foliage": (0.72, 0.09, 0.04, 0.03, 0.74, 0.62, 0.55),
        "nitrogen_deficiency": (0.42, 0.34, 0.08, 0.05, 0.56, 0.61, 0.47),
        "water_stress": (0.35, 0.18, 0.23, 0.07, 0.38, 0.41, 0.44),
        "fungal_risk": (0.31, 0.19, 0.19, 0.24, 0.49, 0.47, 0.63),
        "pest_damage": (0.38, 0.16, 0.15, 0.28, 0.43, 0.52, 0.58),
    }

    labels = list(VISION_LABELS)
    per_label = max(1, size // len(labels))

    for label in labels:
        prototype = prototypes[label]
        for _ in range(per_label):
            features = [_clamp(rng.gauss(center, 0.07), 0.0, 1.0) for center in prototype]
            dominant = max(features[0], features[1], features[2], features[3])
            if dominant > 0.95:
                features = [_clamp(value * 0.9, 0.0, 1.0) for value in features]
            rows.append({"features": features, "targets": {"vision_label": label}})

    rng.shuffle(rows)
    return rows
