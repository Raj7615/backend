from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class SyncUserRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1)
    phone: str | None = Field(default=None, min_length=3)


class UserRead(ORMModel):
    id: str
    firebase_uid: str
    name: str | None
    phone: str | None
    created_at: datetime
