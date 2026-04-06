from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.ml.algorithms import GaussianNaiveBayesClassifier, LinearRegressor
from app.ml.constants import ARTIFACT_FILE_NAME, MODEL_VERSION, TELEMETRY_FEATURE_NAMES, VISION_FEATURE_NAMES
from app.ml.datasets import build_telemetry_training_rows, build_vision_training_rows
from app.ml.features import build_telemetry_features, build_vision_features


def _round(value: float, digits: int = 2) -> float:
    return round(float(value), digits)


def _blend_name(nitrogen: float, phosphorus: float, potassium: float) -> str:
    ratio = [max(0, round(nitrogen / 5)), max(0, round(phosphorus / 5)), max(0, round(potassium / 5))]
    if sum(ratio) == 0:
        return "No immediate fertilizer dose"
    return f"NPK {ratio[0]}:{ratio[1]}:{ratio[2]}"


def _recommendation_text(label: str) -> str:
    mapping = {
        "healthy_foliage": "Leaf color and canopy look stable. Continue the current crop care routine.",
        "nitrogen_deficiency": "Leaf yellowing suggests nutrient stress. Review nitrogen supplementation.",
        "water_stress": "Canopy and color patterns indicate water stress. Check irrigation scheduling.",
        "fungal_risk": "Spotting and browning patterns look disease-prone. Scout for fungal symptoms early.",
        "pest_damage": "Patchy damage patterns suggest pest pressure. Inspect leaf undersides and stems.",
    }
    return mapping.get(label, "Monitor the crop image findings with the field team.")


@dataclass
class ModelBundle:
    metadata: dict[str, Any]
    health_regressor: LinearRegressor
    irrigation_regressor: LinearRegressor
    fertilizer_n_regressor: LinearRegressor
    fertilizer_p_regressor: LinearRegressor
    fertilizer_k_regressor: LinearRegressor
    health_status_classifier: GaussianNaiveBayesClassifier
    disease_risk_classifier: GaussianNaiveBayesClassifier
    pest_risk_classifier: GaussianNaiveBayesClassifier
    weather_risk_classifier: GaussianNaiveBayesClassifier
    crop_classifier: GaussianNaiveBayesClassifier
    vision_classifier: GaussianNaiveBayesClassifier

    def to_dict(self) -> dict[str, Any]:
        return {
            "metadata": self.metadata,
            "models": {
                "health_regressor": self.health_regressor.to_dict(),
                "irrigation_regressor": self.irrigation_regressor.to_dict(),
                "fertilizer_n_regressor": self.fertilizer_n_regressor.to_dict(),
                "fertilizer_p_regressor": self.fertilizer_p_regressor.to_dict(),
                "fertilizer_k_regressor": self.fertilizer_k_regressor.to_dict(),
                "health_status_classifier": self.health_status_classifier.to_dict(),
                "disease_risk_classifier": self.disease_risk_classifier.to_dict(),
                "pest_risk_classifier": self.pest_risk_classifier.to_dict(),
                "weather_risk_classifier": self.weather_risk_classifier.to_dict(),
                "crop_classifier": self.crop_classifier.to_dict(),
                "vision_classifier": self.vision_classifier.to_dict(),
            },
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "ModelBundle":
        models = payload["models"]
        return cls(
            metadata=payload["metadata"],
            health_regressor=LinearRegressor.from_dict(models["health_regressor"]),
            irrigation_regressor=LinearRegressor.from_dict(models["irrigation_regressor"]),
            fertilizer_n_regressor=LinearRegressor.from_dict(models["fertilizer_n_regressor"]),
            fertilizer_p_regressor=LinearRegressor.from_dict(models["fertilizer_p_regressor"]),
            fertilizer_k_regressor=LinearRegressor.from_dict(models["fertilizer_k_regressor"]),
            health_status_classifier=GaussianNaiveBayesClassifier.from_dict(models["health_status_classifier"]),
            disease_risk_classifier=GaussianNaiveBayesClassifier.from_dict(models["disease_risk_classifier"]),
            pest_risk_classifier=GaussianNaiveBayesClassifier.from_dict(models["pest_risk_classifier"]),
            weather_risk_classifier=GaussianNaiveBayesClassifier.from_dict(models["weather_risk_classifier"]),
            crop_classifier=GaussianNaiveBayesClassifier.from_dict(models["crop_classifier"]),
            vision_classifier=GaussianNaiveBayesClassifier.from_dict(models["vision_classifier"]),
        )


def train_default_bundle() -> ModelBundle:
    telemetry_rows = build_telemetry_training_rows()
    vision_rows = build_vision_training_rows()
    telemetry_vectors = [row["features"] for row in telemetry_rows]
    targets = [row["targets"] for row in telemetry_rows]

    metadata = {
        "model_version": MODEL_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "telemetry_feature_names": TELEMETRY_FEATURE_NAMES,
        "vision_feature_names": VISION_FEATURE_NAMES,
        "training": {
            "telemetry_rows": len(telemetry_rows),
            "vision_rows": len(vision_rows),
            "source": "synthetic_baseline",
        },
    }

    return ModelBundle(
        metadata=metadata,
        health_regressor=LinearRegressor.fit(
            TELEMETRY_FEATURE_NAMES,
            telemetry_vectors,
            [target["health_score"] for target in targets],
            target_min=0.0,
            target_max=100.0,
        ),
        irrigation_regressor=LinearRegressor.fit(
            TELEMETRY_FEATURE_NAMES,
            telemetry_vectors,
            [target["irrigation_need_mm"] for target in targets],
            target_min=0.0,
            target_max=60.0,
        ),
        fertilizer_n_regressor=LinearRegressor.fit(
            TELEMETRY_FEATURE_NAMES,
            telemetry_vectors,
            [target["fertilizer_n_kg_ha"] for target in targets],
            target_min=0.0,
            target_max=120.0,
        ),
        fertilizer_p_regressor=LinearRegressor.fit(
            TELEMETRY_FEATURE_NAMES,
            telemetry_vectors,
            [target["fertilizer_p_kg_ha"] for target in targets],
            target_min=0.0,
            target_max=80.0,
        ),
        fertilizer_k_regressor=LinearRegressor.fit(
            TELEMETRY_FEATURE_NAMES,
            telemetry_vectors,
            [target["fertilizer_k_kg_ha"] for target in targets],
            target_min=0.0,
            target_max=90.0,
        ),
        health_status_classifier=GaussianNaiveBayesClassifier.fit(
            TELEMETRY_FEATURE_NAMES,
            telemetry_vectors,
            [target["health_status"] for target in targets],
        ),
        disease_risk_classifier=GaussianNaiveBayesClassifier.fit(
            TELEMETRY_FEATURE_NAMES,
            telemetry_vectors,
            [target["disease_risk"] for target in targets],
        ),
        pest_risk_classifier=GaussianNaiveBayesClassifier.fit(
            TELEMETRY_FEATURE_NAMES,
            telemetry_vectors,
            [target["pest_risk"] for target in targets],
        ),
        weather_risk_classifier=GaussianNaiveBayesClassifier.fit(
            TELEMETRY_FEATURE_NAMES,
            telemetry_vectors,
            [target["weather_risk"] for target in targets],
        ),
        crop_classifier=GaussianNaiveBayesClassifier.fit(
            TELEMETRY_FEATURE_NAMES,
            telemetry_vectors,
            [target["crop_label"] for target in targets],
        ),
        vision_classifier=GaussianNaiveBayesClassifier.fit(
            VISION_FEATURE_NAMES,
            [row["features"] for row in vision_rows],
            [row["targets"]["vision_label"] for row in vision_rows],
        ),
    )


class ModelService:
    def __init__(self) -> None:
        self._bundle: ModelBundle | None = None

    @property
    def artifact_path(self) -> Path:
        return settings.ml_artifacts_dir / ARTIFACT_FILE_NAME

    def _save_bundle(self, bundle: ModelBundle) -> None:
        self.artifact_path.parent.mkdir(parents=True, exist_ok=True)
        self.artifact_path.write_text(json.dumps(bundle.to_dict(), indent=2), encoding="utf-8")

    def _load_bundle(self) -> ModelBundle | None:
        if not self.artifact_path.exists():
            return None
        payload = json.loads(self.artifact_path.read_text(encoding="utf-8"))
        return ModelBundle.from_dict(payload)

    def get_bundle(self) -> ModelBundle:
        if self._bundle is not None:
            return self._bundle

        bundle = self._load_bundle()
        if bundle is not None:
            self._bundle = bundle
            return bundle

        if not settings.auto_train_ml_models:
            raise RuntimeError("ML model artifacts are missing and AUTO_TRAIN_ML_MODELS is disabled.")

        bundle = train_default_bundle()
        self._save_bundle(bundle)
        self._bundle = bundle
        return bundle

    def ensure_artifacts(self) -> Path:
        self.get_bundle()
        return self.artifact_path

    def retrain_models(self) -> dict[str, Any]:
        bundle = train_default_bundle()
        self._save_bundle(bundle)
        self._bundle = bundle
        return {
            "model_version": bundle.metadata["model_version"],
            "generated_at": bundle.metadata["generated_at"],
            "artifact_path": str(self.artifact_path),
            "telemetry_rows": bundle.metadata["training"]["telemetry_rows"],
            "vision_rows": bundle.metadata["training"]["vision_rows"],
            "training_source": bundle.metadata["training"]["source"],
        }

    def describe_models(self) -> dict[str, Any]:
        bundle = self.get_bundle()
        return {
            "model_version": bundle.metadata["model_version"],
            "generated_at": bundle.metadata["generated_at"],
            "artifact_path": str(self.artifact_path),
            "telemetry_feature_names": TELEMETRY_FEATURE_NAMES,
            "vision_feature_names": VISION_FEATURE_NAMES,
            "trained_models": [
                "health_regressor",
                "health_status_classifier",
                "disease_risk_classifier",
                "pest_risk_classifier",
                "weather_risk_classifier",
                "irrigation_regressor",
                "fertilizer_n_regressor",
                "fertilizer_p_regressor",
                "fertilizer_k_regressor",
                "crop_classifier",
                "vision_classifier",
            ],
        }

    def predict_farm(
        self,
        *,
        farm: Any | None,
        sensor_data: dict[str, Any] | None,
        weather_data: dict[str, Any] | None,
        satellite_data: dict[str, Any] | None,
    ) -> dict[str, Any]:
        bundle = self.get_bundle()
        feature_bundle = build_telemetry_features(
            farm=farm,
            sensor_data=sensor_data,
            weather_data=weather_data,
            satellite_data=satellite_data,
        )
        vector = feature_bundle.vector()

        health_score = int(round(bundle.health_regressor.predict_row(vector)))
        health_probabilities = bundle.health_status_classifier.predict_proba_row(vector)
        disease_probabilities = bundle.disease_risk_classifier.predict_proba_row(vector)
        pest_probabilities = bundle.pest_risk_classifier.predict_proba_row(vector)
        weather_probabilities = bundle.weather_risk_classifier.predict_proba_row(vector)
        crop_probabilities = bundle.crop_classifier.predict_proba_row(vector)

        nitrogen = _round(bundle.fertilizer_n_regressor.predict_row(vector))
        phosphorus = _round(bundle.fertilizer_p_regressor.predict_row(vector))
        potassium = _round(bundle.fertilizer_k_regressor.predict_row(vector))

        return {
            "model_version": bundle.metadata["model_version"],
            "model_source": bundle.metadata["training"]["source"],
            "health_score": health_score,
            "health_status": max(health_probabilities.items(), key=lambda item: item[1])[0],
            "health_status_probabilities": {key: _round(value, 4) for key, value in health_probabilities.items()},
            "disease_risk": max(disease_probabilities.items(), key=lambda item: item[1])[0],
            "disease_risk_probabilities": {key: _round(value, 4) for key, value in disease_probabilities.items()},
            "pest_risk": max(pest_probabilities.items(), key=lambda item: item[1])[0],
            "pest_risk_probabilities": {key: _round(value, 4) for key, value in pest_probabilities.items()},
            "weather_risk": max(weather_probabilities.items(), key=lambda item: item[1])[0],
            "weather_risk_probabilities": {key: _round(value, 4) for key, value in weather_probabilities.items()},
            "irrigation_need_mm": _round(bundle.irrigation_regressor.predict_row(vector)),
            "fertilizer_plan": {
                "nitrogen_kg_ha": nitrogen,
                "phosphorus_kg_ha": phosphorus,
                "potassium_kg_ha": potassium,
                "fertilizer_blend": _blend_name(nitrogen, phosphorus, potassium),
            },
            "recommended_crops": [
                {"crop": label, "score": _round(score, 4)}
                for label, score in sorted(crop_probabilities.items(), key=lambda item: item[1], reverse=True)[:3]
            ],
            "features_used": {name: _round(value, 4) for name, value in feature_bundle.features.items()},
            "missing_inputs": feature_bundle.missing_inputs,
            "raw_inputs": feature_bundle.raw_inputs,
        }

    def predict_crop_image(
        self,
        *,
        descriptors: dict[str, Any],
        crop_type: str | None = None,
        growth_stage: str | None = None,
    ) -> dict[str, Any]:
        bundle = self.get_bundle()
        features = build_vision_features(descriptors)
        vector = [features[name] for name in VISION_FEATURE_NAMES]
        probabilities = bundle.vision_classifier.predict_proba_row(vector)
        label = max(probabilities.items(), key=lambda item: item[1])[0]

        if label in {"fungal_risk", "pest_damage"}:
            disease_risk = "high"
            stress_level = "high"
        elif label in {"nitrogen_deficiency", "water_stress"}:
            disease_risk = "moderate"
            stress_level = "moderate"
        else:
            disease_risk = "low"
            stress_level = "low"

        return {
            "model_version": bundle.metadata["model_version"],
            "crop_type": crop_type,
            "growth_stage": growth_stage,
            "primary_label": label,
            "confidence": _round(probabilities[label], 4),
            "class_probabilities": {key: _round(value, 4) for key, value in probabilities.items()},
            "disease_risk": disease_risk,
            "stress_level": stress_level,
            "descriptors": {name: _round(value, 4) for name, value in features.items()},
            "advisory": _recommendation_text(label),
        }


model_service = ModelService()
