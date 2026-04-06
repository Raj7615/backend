from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import or_, select

from app.api.deps import CurrentUser, DbSession, ensure_farm_access, ensure_farm_write_access
from app.models import Farm, FarmBoundary, FarmMember, FarmMemberRole, User
from app.schemas.farm import (
    FarmBoundaryCreate,
    FarmBoundaryRead,
    FarmCreate,
    FarmMemberCreate,
    FarmMemberRead,
    FarmRead,
)


router = APIRouter(prefix="/farms", tags=["farms"])


def _serialize_geo(value):
    if value is None or isinstance(value, str):
        return value
    return json.dumps(value)


@router.post("/", response_model=FarmRead)
def create_farm(payload: FarmCreate, db: DbSession, user: CurrentUser) -> FarmRead:
    farm = Farm(
        user_id=user.id,
        farm_name=payload.farm_name,
        location_name=payload.location_name,
        area_sq_m=payload.area_sq_m,
        centroid=_serialize_geo(payload.centroid),
    )
    db.add(farm)
    db.flush()
    db.add(FarmMember(farm_id=farm.id, user_id=user.id, role=FarmMemberRole.OWNER))
    db.commit()
    db.refresh(farm)
    return FarmRead.model_validate(farm)


@router.get("/", response_model=list[FarmRead])
def list_farms(db: DbSession, user: CurrentUser) -> list[FarmRead]:
    farms = list(
        db.scalars(
            select(Farm)
            .outerjoin(FarmMember, FarmMember.farm_id == Farm.id)
            .where(
                Farm.deleted_at.is_(None),
                or_(Farm.user_id == user.id, FarmMember.user_id == user.id),
            )
            .order_by(Farm.created_at.desc())
        )
    )
    unique_farms = {farm.id: farm for farm in farms}
    return [FarmRead.model_validate(farm) for farm in unique_farms.values()]


@router.get("/{farm_id}", response_model=FarmRead)
def get_farm(farm_id: str, db: DbSession, user: CurrentUser) -> FarmRead:
    farm = ensure_farm_access(db, farm_id, user.id)
    return FarmRead.model_validate(farm)


@router.post("/{farm_id}/members", response_model=FarmMemberRead)
def add_member(
    farm_id: str,
    payload: FarmMemberCreate,
    db: DbSession,
    user: CurrentUser,
) -> FarmMemberRead:
    farm = ensure_farm_write_access(db, farm_id, user.id)
    member_user = db.get(User, payload.user_id)
    if member_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    existing = db.scalar(select(FarmMember).where(FarmMember.farm_id == farm.id, FarmMember.user_id == payload.user_id))
    if existing is not None:
        existing.role = payload.role
        db.commit()
        db.refresh(existing)
        return FarmMemberRead.model_validate(existing)

    member = FarmMember(farm_id=farm.id, user_id=payload.user_id, role=payload.role)
    db.add(member)
    db.commit()
    db.refresh(member)
    return FarmMemberRead.model_validate(member)


@router.get("/{farm_id}/members", response_model=list[FarmMemberRead])
def list_members(farm_id: str, db: DbSession, user: CurrentUser) -> list[FarmMemberRead]:
    ensure_farm_access(db, farm_id, user.id)
    members = list(db.scalars(select(FarmMember).where(FarmMember.farm_id == farm_id).order_by(FarmMember.created_at.desc())))
    return [FarmMemberRead.model_validate(member) for member in members]


@router.post("/{farm_id}/boundaries", response_model=FarmBoundaryRead)
def add_boundary(
    farm_id: str,
    payload: FarmBoundaryCreate,
    db: DbSession,
    user: CurrentUser,
) -> FarmBoundaryRead:
    farm = ensure_farm_write_access(db, farm_id, user.id)
    if payload.is_active:
        for boundary in db.scalars(select(FarmBoundary).where(FarmBoundary.farm_id == farm.id, FarmBoundary.is_active.is_(True))):
            boundary.is_active = False

    boundary = FarmBoundary(
        farm_id=farm.id,
        boundary=_serialize_geo(payload.boundary),
        version=payload.version,
        is_active=payload.is_active,
    )
    db.add(boundary)
    db.commit()
    db.refresh(boundary)
    return FarmBoundaryRead.model_validate(boundary)


@router.get("/{farm_id}/boundaries", response_model=list[FarmBoundaryRead])
def list_boundaries(farm_id: str, db: DbSession, user: CurrentUser) -> list[FarmBoundaryRead]:
    ensure_farm_access(db, farm_id, user.id)
    boundaries = list(
        db.scalars(
            select(FarmBoundary)
            .where(FarmBoundary.farm_id == farm_id)
            .order_by(FarmBoundary.created_at.desc())
        )
    )
    return [FarmBoundaryRead.model_validate(boundary) for boundary in boundaries]
