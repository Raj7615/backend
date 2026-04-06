from __future__ import annotations

import json
import os
from functools import lru_cache
from typing import Any

from app.core.config import settings


class FirebaseConfigurationError(RuntimeError):
    pass


def _load_firebase_admin():
    try:
        import firebase_admin
        from firebase_admin import auth, credentials
    except ImportError as exc:
        raise FirebaseConfigurationError(
            "Firebase Admin SDK is not installed. Run `pip install -r requirements.txt`."
        ) from exc
    return firebase_admin, auth, credentials


def _build_credential(credentials_module):
    if settings.firebase_service_account_json:
        try:
            service_account = json.loads(settings.firebase_service_account_json)
        except json.JSONDecodeError as exc:
            raise FirebaseConfigurationError(
                "FIREBASE_SERVICE_ACCOUNT_JSON is not valid JSON."
            ) from exc
        return credentials_module.Certificate(service_account)

    if settings.firebase_service_account_file:
        if not settings.firebase_service_account_file.exists():
            raise FirebaseConfigurationError(
                f"FIREBASE_SERVICE_ACCOUNT_FILE was not found: {settings.firebase_service_account_file}"
            )
        return credentials_module.Certificate(str(settings.firebase_service_account_file))

    if os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        return credentials_module.ApplicationDefault()

    raise FirebaseConfigurationError(
        "Firebase auth is not configured. Set FIREBASE_SERVICE_ACCOUNT_FILE, "
        "FIREBASE_SERVICE_ACCOUNT_JSON, or GOOGLE_APPLICATION_CREDENTIALS."
    )


@lru_cache(maxsize=1)
def get_firebase_app():
    firebase_admin, _, credentials_module = _load_firebase_admin()
    try:
        return firebase_admin.get_app()
    except ValueError:
        credential = _build_credential(credentials_module)
        options = {"projectId": settings.firebase_project_id} if settings.firebase_project_id else None
        return firebase_admin.initialize_app(credential=credential, options=options)


def verify_firebase_id_token(id_token: str) -> dict[str, Any]:
    _, auth, _ = _load_firebase_admin()
    return auth.verify_id_token(id_token, app=get_firebase_app())
