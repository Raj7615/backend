# Pipelines

## Why This Layer Exists

The project brief describes a modular AI orchestration flow where each data source is processed independently before fusion and report generation.

The backend now implements that as explicit pipelines instead of one-off route logic.

## Implemented Pipelines

### Ingestion

- `sensor_ingestion`
- `weather_ingestion`
- `satellite_ingestion`

These pipelines:

- validate payloads
- normalize ranges
- compute derived metrics
- persist Mongo documents
- create `activity_logs`
- store orchestration traces in `pipeline_runs`

### Feature Engineering

- `telemetry_fusion`

This pipeline:

- resolves latest or inline telemetry
- engineers model-ready features
- runs prediction preview
- returns health, risk, irrigation, fertilizer, and crop recommendation outputs

### Analysis

- `farm_health_analysis`
- `crop_image_analysis`

The first creates relational reports and insights. The second stores crop-image inference traces in Mongo.

### Orchestration

- `full_farm_report`

This pipeline can:

- ingest fresh telemetry
- run the farm analysis
- append crop-image analysis
- return a single combined response for the mobile app

### MLOps

- `model_training`

This pipeline rebuilds the baseline artifact bundle used by the backend.

## API Surface

- `GET /api/v1/pipelines/catalog`
- `POST /api/v1/pipelines/fusion`
- `POST /api/v1/pipelines/full-report`
- `POST /api/v1/pipelines/train-models`
- `GET /api/v1/pipelines/runs`
- `GET /api/v1/pipelines/runs/{run_id}`

## Storage

Pipeline execution history is stored in the Mongo collection:

- `pipeline_runs`

That gives the team a durable trace of what was run, which farm it affected, what inputs were used, and which steps completed.
