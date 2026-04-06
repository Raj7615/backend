from __future__ import annotations

import mimetypes
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings


class StorageService:
    def save_upload(self, upload: UploadFile, folder: str) -> tuple[str, str]:
        content = upload.file.read()
        if not content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty",
            )
        return self.save_bytes(
            content,
            upload.filename or "file.bin",
            folder,
            upload.content_type,
        )

    def save_bytes(
        self,
        content: bytes,
        file_name: str,
        folder: str,
        content_type: str | None = None,
    ) -> tuple[str, str]:
        if settings.storage_backend != "local":
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail=(
                    "This scaffold includes a working local storage adapter. "
                    "S3 can be switched on later by replacing this service."
                ),
            )

        folder_path = settings.local_storage_root / folder
        folder_path.mkdir(parents=True, exist_ok=True)
        stored_name = f"{uuid4()}_{Path(file_name).name}"
        file_path = folder_path / stored_name
        file_path.write_bytes(content)
        storage_key = str(file_path.relative_to(settings.local_storage_root)).replace("\\", "/")
        mime_type = content_type or mimetypes.guess_type(file_name)[0] or "application/octet-stream"
        return storage_key, mime_type

    def resolve_local_path(self, storage_key: str) -> Path:
        return settings.local_storage_root / storage_key


storage_service = StorageService()
