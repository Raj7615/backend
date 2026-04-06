from __future__ import annotations

MODEL_VERSION = "ffhr-baseline-2026.04"
ARTIFACT_FILE_NAME = "ffhr_baseline_models.json"

TELEMETRY_FEATURE_NAMES = [
    "ndvi",
    "soil_moisture",
    "temperature",
    "humidity",
    "rainfall_mm",
    "wind_speed_kph",
    "soil_ph",
    "nitrogen_ppm",
    "phosphorus_ppm",
    "potassium_ppm",
    "organic_carbon_pct",
    "area_sq_m_log",
    "moisture_deficit",
    "temperature_stress",
    "disease_pressure",
    "nutrient_gap",
    "rainfall_stress",
    "wind_stress",
    "condition_risk",
]

VISION_FEATURE_NAMES = [
    "green_ratio",
    "yellow_ratio",
    "brown_ratio",
    "spot_ratio",
    "canopy_density",
    "brightness",
    "texture_score",
]

RISK_LABELS = ["low", "moderate", "high"]
HEALTH_STATUS_LABELS = ["critical", "stressed", "watch", "healthy"]
CROP_LABELS = ["Rice", "Wheat", "Maize", "Soybean", "Cotton", "Millets", "Pulses"]
VISION_LABELS = [
    "healthy_foliage",
    "nitrogen_deficiency",
    "water_stress",
    "fungal_risk",
    "pest_damage",
]

DEFAULT_FEATURE_VALUES = {
    "ndvi": 0.58,
    "soil_moisture": 35.0,
    "temperature": 29.0,
    "humidity": 60.0,
    "rainfall_mm": 4.0,
    "wind_speed_kph": 10.0,
    "soil_ph": 6.7,
    "nitrogen_ppm": 62.0,
    "phosphorus_ppm": 36.0,
    "potassium_ppm": 48.0,
    "organic_carbon_pct": 1.2,
    "area_sq_m": 4000.0,
    "condition_risk": 0.25,
}
