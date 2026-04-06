# ML Models

## What Is Included

The backend now ships with a baseline model bundle stored in:

- `app/ml/artifacts/ffhr_baseline_models.json`

The bundle is trained from synthetic agronomic data so the project runs immediately, even before you collect real farm labels.

## Model Set

### Telemetry Fusion Models

- `health_regressor`
- `health_status_classifier`
- `disease_risk_classifier`
- `pest_risk_classifier`
- `weather_risk_classifier`
- `irrigation_regressor`
- `fertilizer_n_regressor`
- `fertilizer_p_regressor`
- `fertilizer_k_regressor`
- `crop_classifier`

### Vision Model

- `vision_classifier`

This classifier consumes crop-image descriptors:

- `green_ratio`
- `yellow_ratio`
- `brown_ratio`
- `spot_ratio`
- `canopy_density`
- `brightness`
- `texture_score`

## Training Strategy

The current release uses deterministic synthetic training data generated from agronomic ranges and stress heuristics derived from the hackathon idea:

- NDVI and canopy vigor
- soil moisture stress
- heat and weather stress
- disease and pest pressure
- nutrient gaps and fertilizer response
- crop suitability by field conditions

That gives you a working baseline today and a retrainable path later.

## How To Retrain

From the backend folder:

```bash
python -m app.ml.bootstrap
```

This regenerates the artifact file if it is missing.

## Next Upgrade Path

When you have real data, replace the synthetic generators with labeled datasets from:

- sensor telemetry history
- weather history
- satellite/NDVI history
- manual farm outcomes
- image labels from agronomists or field surveys

The service layer and API contracts can stay the same while the artifact is retrained with real labels.
