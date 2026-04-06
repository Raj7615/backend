import unittest
from datetime import datetime, timezone

from app.schemas.telemetry import SatelliteDataCreate, SensorDataCreate, WeatherDataCreate
from app.services.pipeline_service import (
    build_fusion_preview,
    normalize_satellite_document,
    normalize_sensor_document,
    normalize_weather_document,
    pipeline_service,
)


class _FarmStub:
    def __init__(self, area_sq_m: float) -> None:
        self.area_sq_m = area_sq_m


class PipelineTests(unittest.TestCase):
    def test_sensor_normalization_clamps_values_and_builds_metrics(self) -> None:
        document = normalize_sensor_document(
            SensorDataCreate(
                farm_id="farm-1",
                sensor_id="sensor-1",
                timestamp=datetime.now(timezone.utc),
                soil_moisture=120.0,
                temperature=33.0,
                humidity=101.0,
            )
        )
        self.assertEqual(document["soil_moisture"], 100.0)
        self.assertEqual(document["humidity"], 100.0)
        self.assertIn("dryness_index", document["derived_metrics"])
        self.assertGreaterEqual(document["quality"]["completeness_score"], 1.0)

    def test_weather_normalization_derives_storm_risk(self) -> None:
        document = normalize_weather_document(
            WeatherDataCreate(
                farm_id="farm-1",
                timestamp=datetime.now(timezone.utc),
                source="manual",
                temperature=39.0,
                humidity=88.0,
                rainfall_mm=24.0,
                wind_speed_kph=30.0,
                condition="Thunderstorm",
            )
        )
        self.assertEqual(document["condition"], "thunderstorm")
        self.assertEqual(document["derived_metrics"]["storm_risk"], "high")
        self.assertGreaterEqual(document["quality"]["fields_present"], 4)

    def test_satellite_normalization_computes_ndvi(self) -> None:
        document = normalize_satellite_document(
            SatelliteDataCreate(
                farm_id="farm-1",
                timestamp=datetime.now(timezone.utc),
                source="sentinel-2",
                bands={"nir": 0.82, "red": 0.21},
            )
        )
        self.assertIsNotNone(document["ndvi"])
        self.assertIn(document["derived_metrics"]["vegetation_vigor"], {"high", "moderate", "low"})

    def test_fusion_preview_returns_predictions(self) -> None:
        preview = build_fusion_preview(
            farm=_FarmStub(area_sq_m=4800.0),
            sensor_data=normalize_sensor_document(
                {
                    "farm_id": "farm-1",
                    "sensor_id": "sensor-1",
                    "timestamp": datetime.now(timezone.utc),
                    "soil_moisture": 24.0,
                    "temperature": 35.0,
                    "humidity": 74.0,
                    "extra_data": {
                        "soil_ph": 5.8,
                        "nitrogen_ppm": 28.0,
                        "phosphorus_ppm": 21.0,
                        "potassium_ppm": 31.0,
                        "organic_carbon_pct": 0.7,
                    },
                }
            ),
            weather_data=normalize_weather_document(
                {
                    "farm_id": "farm-1",
                    "timestamp": datetime.now(timezone.utc),
                    "source": "manual",
                    "temperature": 36.0,
                    "humidity": 70.0,
                    "rainfall_mm": 2.0,
                    "wind_speed_kph": 11.0,
                    "condition": "hot",
                }
            ),
            satellite_data=normalize_satellite_document(
                {
                    "farm_id": "farm-1",
                    "timestamp": datetime.now(timezone.utc),
                    "source": "sentinel-2",
                    "ndvi": 0.39,
                }
            ),
        )
        self.assertIn("features", preview)
        self.assertIn("prediction_summary", preview)
        self.assertIn(preview["prediction_summary"]["health_status"], {"healthy", "watch", "stressed", "critical"})
        self.assertEqual(len(preview["prediction_summary"]["recommended_crops"]), 3)

    def test_pipeline_catalog_contains_orchestration(self) -> None:
        catalog = pipeline_service.list_catalog()
        names = {item["pipeline_name"] for item in catalog}
        self.assertIn("full_farm_report", names)
        self.assertIn("model_training", names)
        self.assertIn("telemetry_fusion", names)


if __name__ == "__main__":
    unittest.main()
