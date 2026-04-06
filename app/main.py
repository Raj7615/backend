from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import admin, analyses, auth, farms, pipelines, reports, telemetry
from app.core.config import settings
from app.db.session import init_db


app = FastAPI(
    title=settings.project_name,
    version="0.1.0",
    description=(
        "Backend for FFHR (Farmer's Farm Health Report) using Supabase/PostgreSQL "
        "for core entities and MongoDB Atlas for telemetry and ML traces."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event() -> None:
    settings.ensure_directories()
    init_db()


@app.get("/")
def root() -> dict[str, str]:
    return {
        "project": settings.project_name,
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
def health() -> dict[str, str | bool]:
    return {
        "status": "ok",
        "database_backend": settings.database_backend,
        "mongo_backend": settings.mongo_backend,
        "firebase_auth_configured": settings.firebase_auth_configured,
        "legacy_uid_header_enabled": settings.allow_legacy_firebase_uid_header,
    }


app.include_router(auth.router, prefix=settings.api_v1_prefix)
app.include_router(farms.router, prefix=settings.api_v1_prefix)
app.include_router(telemetry.router, prefix=settings.api_v1_prefix)
app.include_router(analyses.router, prefix=settings.api_v1_prefix)
app.include_router(pipelines.router, prefix=settings.api_v1_prefix)
app.include_router(reports.router, prefix=settings.api_v1_prefix)
app.include_router(admin.router, prefix=settings.api_v1_prefix)
