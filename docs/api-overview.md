# API Overview

## Identity Model

The backend now expects the app to identify the current user through:

- `Authorization: Bearer <Firebase ID token>`

The verified Firebase token is matched against `users.firebase_uid`.

For local development only, `X-Firebase-UID` can still be used when
`ALLOW_LEGACY_FIREBASE_UID_HEADER=true`.

## Endpoints

### Auth

- `POST /api/v1/auth/sync-user`
- `GET /api/v1/auth/me`

### Farms

- `POST /api/v1/farms/`
- `GET /api/v1/farms/`
- `GET /api/v1/farms/{farm_id}`
- `POST /api/v1/farms/{farm_id}/members`
- `GET /api/v1/farms/{farm_id}/members`
- `POST /api/v1/farms/{farm_id}/boundaries`
- `GET /api/v1/farms/{farm_id}/boundaries`

### Telemetry Ingestion

- `POST /api/v1/telemetry/sensor`
- `POST /api/v1/telemetry/weather`
- `POST /api/v1/telemetry/satellite`
- `POST /api/v1/telemetry/activity`
- `GET /api/v1/telemetry/farms/{farm_id}/latest`

### Analysis

- `POST /api/v1/analyses/run`
- `GET /api/v1/analyses/models`
- `POST /api/v1/analyses/crop-image`

`POST /api/v1/analyses/run` reads the latest Mongo telemetry for the farm and creates:

- a relational `reports` row
- related `insights`
- a Mongo `ml_runs` document
- a Mongo `farms_snapshots` document
- a Mongo `activity_logs` entry

It also returns model outputs for:

- health score and health status
- disease risk
- pest risk
- weather impact risk
- irrigation demand
- fertilizer dose
- top crop recommendations

`GET /api/v1/analyses/models` returns the active artifact version and the trained model names.

`POST /api/v1/analyses/crop-image` runs the crop-vision classifier on image descriptors and stores the run in `ml_runs`.

### Pipelines

- `GET /api/v1/pipelines/catalog`
- `POST /api/v1/pipelines/fusion`
- `POST /api/v1/pipelines/full-report`
- `POST /api/v1/pipelines/train-models`
- `GET /api/v1/pipelines/runs`
- `GET /api/v1/pipelines/runs/{run_id}`

These endpoints expose the orchestration layer directly.

- `fusion` previews feature engineering and predictions without creating a relational report
- `full-report` can ingest telemetry, run analysis, and append crop-image inference in one call
- `train-models` rebuilds the local baseline model artifact
- `runs` exposes pipeline execution history stored in MongoDB

### Reports

- `GET /api/v1/reports/`
- `GET /api/v1/reports/{report_id}`

### Admin / Overview

- `GET /api/v1/admin/overview`

## End-to-End Workflow

1. Android app authenticates user with Firebase.
2. App gets a Firebase ID token from the signed-in user.
3. App calls `sync-user` with `Authorization: Bearer <idToken>`.
4. User creates a farm and optional members and boundaries.
5. Sensor, weather, and satellite data are ingested into MongoDB.
6. App triggers `POST /analyses/run`.
7. Backend creates a farm report in Supabase-style relational tables and stores run telemetry in Mongo.
8. Optional image descriptors can be sent to `POST /analyses/crop-image` for foliage stress classification.

Pipeline-based flow:

1. App uploads inline telemetry or relies on latest Mongo telemetry.
2. App calls `POST /pipelines/fusion` for a preview.
3. App calls `POST /pipelines/full-report` for end-to-end orchestration.
4. App checks `GET /pipelines/runs` if it needs workflow history.

## Output Model

- Supabase tables are optimized for app UI and report history.
- Mongo collections are optimized for telemetry and ML traceability.
