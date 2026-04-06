from __future__ import annotations

from datetime import date, datetime
from enum import Enum

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum as SQLEnum,
    Float,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDPrimaryKeyMixin


class FarmMemberRole(str, Enum):
    OWNER = "owner"
    EDITOR = "editor"
    VIEWER = "viewer"


class InsightSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class User(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "users"

    firebase_uid: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    name: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    owned_farms: Mapped[list["Farm"]] = relationship(back_populates="owner")
    farm_memberships: Mapped[list["FarmMember"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )


class Farm(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "farms"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    farm_name: Mapped[str] = mapped_column(Text, nullable=False)
    location_name: Mapped[str | None] = mapped_column(Text)
    area_sq_m: Mapped[float | None] = mapped_column(Float)
    # Stored as GeoJSON text locally; use PostGIS geography(Point, 4326) in Supabase.
    centroid: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        server_default=func.now(),
        onupdate=func.now(),
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    owner: Mapped["User"] = relationship(back_populates="owned_farms")
    members: Mapped[list["FarmMember"]] = relationship(
        back_populates="farm",
        cascade="all, delete-orphan",
    )
    boundaries: Mapped[list["FarmBoundary"]] = relationship(
        back_populates="farm",
        cascade="all, delete-orphan",
    )
    reports: Mapped[list["Report"]] = relationship(
        back_populates="farm",
        cascade="all, delete-orphan",
    )


class FarmMember(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "farm_members"
    __table_args__ = (UniqueConstraint("farm_id", "user_id", name="uq_farm_members_farm_user"),)

    farm_id: Mapped[str] = mapped_column(ForeignKey("farms.id"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    role: Mapped[FarmMemberRole] = mapped_column(
        SQLEnum(FarmMemberRole, name="farm_member_role"),
        nullable=False,
        default=FarmMemberRole.VIEWER,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    farm: Mapped["Farm"] = relationship(back_populates="members")
    user: Mapped["User"] = relationship(back_populates="farm_memberships")


class FarmBoundary(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "farm_boundaries"

    farm_id: Mapped[str] = mapped_column(ForeignKey("farms.id"), nullable=False, index=True)
    # Stored as GeoJSON text locally; use PostGIS geography(Polygon, 4326) in Supabase.
    boundary: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int | None] = mapped_column(nullable=True, default=1)
    is_active: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, server_default=func.now())

    farm: Mapped["Farm"] = relationship(back_populates="boundaries")


class Report(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "reports"

    farm_id: Mapped[str] = mapped_column(ForeignKey("farms.id"), nullable=False, index=True)
    report_date: Mapped[date] = mapped_column(Date, nullable=False)
    ndvi: Mapped[float | None] = mapped_column(Float)
    soil_moisture: Mapped[float | None] = mapped_column(Float)
    temperature: Mapped[float | None] = mapped_column(Float)
    health_status: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, server_default=func.now())

    farm: Mapped["Farm"] = relationship(back_populates="reports")
    insights: Mapped[list["Insight"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
    )


class Insight(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "insights"

    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), nullable=False, index=True)
    category: Mapped[str | None] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[InsightSeverity | None] = mapped_column(
        SQLEnum(InsightSeverity, name="insight_severity"),
        nullable=True,
    )
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, server_default=func.now())

    report: Mapped["Report"] = relationship(back_populates="insights")
