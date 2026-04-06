import unittest

from app.ml.service import model_service


class _FarmStub:
    def __init__(self, area_sq_m: float) -> None:
        self.area_sq_m = area_sq_m


class ModelServiceTests(unittest.TestCase):
    def test_describe_models(self) -> None:
        description = model_service.describe_models()
        self.assertEqual(description["model_version"], "ffhr-baseline-2026.04")
        self.assertIn("health_regressor", description["trained_models"])
        self.assertTrue(description["artifact_path"].endswith("ffhr_baseline_models.json"))

    def test_predict_farm_outputs_expected_structure(self) -> None:
        prediction = model_service.predict_farm(
            farm=_FarmStub(area_sq_m=5600),
            sensor_data={
                "soil_moisture": 18.5,
                "temperature": 38.2,
                "humidity": 81.0,
                "extra_data": {
                    "soil_ph": 5.6,
                    "nitrogen_ppm": 24,
                    "phosphorus_ppm": 18,
                    "potassium_ppm": 28,
                    "organic_carbon_pct": 0.6,
                },
            },
            weather_data={
                "temperature": 37.8,
                "humidity": 78.0,
                "rainfall_mm": 1.0,
                "wind_speed_kph": 9.0,
                "condition": "hot and cloudy",
            },
            satellite_data={"ndvi": 0.34},
        )

        self.assertGreaterEqual(prediction["health_score"], 0)
        self.assertLessEqual(prediction["health_score"], 100)
        self.assertIn(prediction["health_status"], {"healthy", "watch", "stressed", "critical"})
        self.assertIn(prediction["disease_risk"], {"low", "moderate", "high"})
        self.assertIn(prediction["pest_risk"], {"low", "moderate", "high"})
        self.assertIn(prediction["weather_risk"], {"low", "moderate", "high"})
        self.assertEqual(len(prediction["recommended_crops"]), 3)
        self.assertGreaterEqual(prediction["irrigation_need_mm"], 0.0)
        self.assertIn("fertilizer_blend", prediction["fertilizer_plan"])
        self.assertIn("ndvi", prediction["features_used"])

    def test_predict_crop_image_for_healthy_canopy(self) -> None:
        result = model_service.predict_crop_image(
            descriptors={
                "green_ratio": 0.82,
                "yellow_ratio": 0.06,
                "brown_ratio": 0.03,
                "spot_ratio": 0.02,
                "canopy_density": 0.8,
                "brightness": 0.62,
                "texture_score": 0.52,
            },
            crop_type="Tomato",
            growth_stage="vegetative",
        )

        self.assertEqual(result["primary_label"], "healthy_foliage")
        self.assertEqual(result["disease_risk"], "low")
        self.assertIn("healthy_foliage", result["class_probabilities"])

    def test_predict_crop_image_for_diseased_canopy(self) -> None:
        result = model_service.predict_crop_image(
            descriptors={
                "green_ratio": 0.24,
                "yellow_ratio": 0.22,
                "brown_ratio": 0.25,
                "spot_ratio": 0.31,
                "canopy_density": 0.4,
                "brightness": 0.43,
                "texture_score": 0.67,
            },
            crop_type="Chili",
            growth_stage="fruiting",
        )

        self.assertIn(result["primary_label"], {"fungal_risk", "pest_damage"})
        self.assertEqual(result["disease_risk"], "high")
        self.assertEqual(result["stress_level"], "high")


if __name__ == "__main__":
    unittest.main()
