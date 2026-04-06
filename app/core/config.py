from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _as_list(value: str | None, default: list[str]) -> list[str]:
    if not value:
        return default
    return [item.strip() for item in value.split(",") if item.strip()]


def _as_text(value: str | None, default: str = "") -> str:
    if value is None:
        return default
    value = value.strip()
    return value or default


class Settings:
    def __init__(self) -> None:
        self.base_dir = Path(__file__).resolve().parents[2]
        load_dotenv(self.base_dir / ".env")
        default_db = f"sqlite:///{(self.base_dir / 'ffhr.db').as_posix()}"
        firebase_service_account_file = _as_text(os.getenv("FIREBASE_SERVICE_ACCOUNT_FILE"))

        self.project_name = _as_text(os.getenv("PROJECT_NAME"), "FFHR Backend")
        self.api_v1_prefix = _as_text(os.getenv("API_V1_PREFIX"), "/api/v1")
        self.debug = _as_bool(os.getenv("DEBUG"), default=False)
        self.database_url = _as_text(os.getenv("DATABASE_URL"), default_db)
        self.mongo_uri = _as_text(os.getenv("MONGO_URI"))
        self.mongo_db_name = _as_text(os.getenv("MONGO_DB_NAME"), "ffhr_db")
        self.storage_backend = _as_text(os.getenv("STORAGE_BACKEND"), "local").lower()
        self.local_storage_root = Path(
            _as_text(
                os.getenv(
                    "LOCAL_STORAGE_ROOT",
                    str((self.base_dir / "storage").resolve()),
                ),
            )
        )
        self.local_mongo_root = Path(
            _as_text(
                os.getenv(
                    "LOCAL_MONGO_ROOT",
                    str((self.local_storage_root / "mongo").resolve()),
                ),
            )
        )
        self.ml_artifacts_dir = Path(
            _as_text(
                os.getenv(
                    "ML_ARTIFACTS_DIR",
                    str((self.base_dir / "app" / "ml" / "artifacts").resolve()),
                ),
            )
        )
        self.auto_train_ml_models = _as_bool(os.getenv("AUTO_TRAIN_ML_MODELS"), default=True)
        self.firebase_project_id = _as_text(os.getenv("FIREBASE_PROJECT_ID"))
        self.firebase_service_account_file = (
            Path(firebase_service_account_file).expanduser()
            if firebase_service_account_file
            else None
        )
        self.firebase_service_account_json = _as_text(os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON"))
        self.allow_legacy_firebase_uid_header = _as_bool(
            os.getenv("ALLOW_LEGACY_FIREBASE_UID_HEADER"),
            default=self.debug,
        )
        self.s3_bucket_name = _as_text(os.getenv("S3_BUCKET_NAME"))
        self.s3_region = _as_text(os.getenv("S3_REGION"), "ap-south-1")
        self.s3_access_key_id = _as_text(os.getenv("S3_ACCESS_KEY_ID"))
        self.s3_secret_access_key = _as_text(os.getenv("S3_SECRET_ACCESS_KEY"))
        self.cors_origins = _as_list(
            os.getenv("CORS_ORIGINS"),
            default=["http://localhost:3000", "http://10.0.2.2:8000"],
        )

    @property
    def database_backend(self) -> str:
        if self.database_url.startswith("sqlite"):
            return "sqlite"
        if self.database_url.startswith("postgresql"):
            return "postgresql"
        return "unknown"

    @property
    def mongo_backend(self) -> str:
        return "mongodb" if self.mongo_uri else "local_json"

    @property
    def firebase_auth_configured(self) -> bool:
        return bool(
            self.firebase_project_id
            or self.firebase_service_account_file
            or self.firebase_service_account_json
            or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        )

    @property
    def reports_dir(self) -> Path:
        return self.local_storage_root / "reports"

    @property
    def uploads_dir(self) -> Path:
        return self.local_storage_root / "uploads"

    def ensure_directories(self) -> None:
        self.local_storage_root.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.local_mongo_root.mkdir(parents=True, exist_ok=True)
        self.ml_artifacts_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
