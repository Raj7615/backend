from __future__ import annotations

from fastapi import APIRouter, Body

from app.api.deps import CurrentUser, DbSession, FirebaseAuth
from app.schemas.auth import SyncUserRequest, UserRead
from app.services.auth_service import sync_user


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/sync-user", response_model=UserRead)
def sync(
    db: DbSession,
    identity: FirebaseAuth,
    payload: SyncUserRequest | None = Body(default=None),
) -> UserRead:
    payload = payload or SyncUserRequest()
    user = sync_user(
        db,
        firebase_uid=identity.uid,
        name=payload.name or identity.name,
        phone=payload.phone or identity.phone_number,
    )
    return UserRead.model_validate(user)


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)
