# Database Architecture

## Actual Production Split

Your shared screenshots show a **hybrid architecture**, and the backend is now aligned to that:

### Supabase / PostgreSQL

- `users`
- `farms`
- `farm_members`
- `farm_boundaries`
- `reports`
- `insights`

### MongoDB Atlas

- `activity_logs`
- `farms_snapshots`
- `ml_runs`
- `pipeline_runs`
- `satellite_data`
- `sensor_data`
- `weather_data`

## Why This Split Makes Sense

- Supabase holds the durable relational entities the Android app queries often.
- MongoDB holds time-series, telemetry, satellite payloads, ML outputs, audit-style event data, and orchestration traces.
- Report generation becomes a bridge:
  relational `reports` and `insights` are created from the latest Mongo telemetry.

## Supabase ER Diagram

```mermaid
erDiagram
    USERS ||--o{ FARMS : owns
    USERS ||--o{ FARM_MEMBERS : joins
    FARMS ||--o{ FARM_MEMBERS : shares
    FARMS ||--o{ FARM_BOUNDARIES : versions
    FARMS ||--o{ REPORTS : generates
    REPORTS ||--o{ INSIGHTS : contains
```

## MongoDB Collection Purpose

### `sensor_data`

Latest IoT or field sensor readings per farm.

Example fields:

- `farm_id`
- `sensor_id`
- `timestamp`
- `soil_moisture`
- `temperature`
- `humidity`

### `weather_data`

Weather observations or forecasts used for analysis.

Suggested fields:

- `farm_id`
- `timestamp`
- `source`
- `temperature`
- `humidity`
- `rainfall_mm`
- `wind_speed_kph`
- `condition`

### `satellite_data`

Remote sensing payloads like Sentinel-2 and derived NDVI.

Example fields:

- `farm_id`
- `timestamp`
- `source`
- `geo`
- `bands`
- `ndvi`

### `ml_runs`

Trace of model or workflow execution for a farm.

Example fields:

- `farm_id`
- `workflow`
- `run_id`
- `output`
- `status`
- `created_at`

### `pipeline_runs`

Trace of orchestration pipelines such as ingestion, fusion, full-report generation, and model training.

Suggested fields:

- `run_id`
- `pipeline_name`
- `status`
- `farm_id`
- `initiated_by`
- `started_at`
- `finished_at`
- `input_summary`
- `output_summary`
- `steps`

### `activity_logs`

Audit trail for farm, telemetry, and report operations.

### `farms_snapshots`

A denormalized historical snapshot of the farm state when a report is generated.

## Changes I Made Beyond The Screenshots

These are the only deliberate tightenings I made:

- `farms.user_id` is treated as required in the backend because every farm needs an owner.
- `farm_members` now has a unique `(farm_id, user_id)` constraint to prevent duplicates.
- The backend uses `firebase_uid` as the app identity key, matching the `users` table.
- In local development, `centroid` and `boundary` are stored as GeoJSON text; in Supabase SQL they map to PostGIS `geography`.
- If MongoDB is not configured, the backend falls back to local JSON-backed collections so development can continue offline.
- `pipeline_runs` was added beyond the screenshots so workflow execution can be audited end to end.

## Local Mapping

- Supabase PostgreSQL -> SQLite by default for local development
- MongoDB Atlas -> local JSON collection files by default when `MONGO_URI` is not set

This keeps the backend runnable even before cloud credentials are wired in.
