"""SQLAlchemy models for road hazards, multi-vehicle reports, and audit lifecycle."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Hazard(Base):
    """Persisted road hazard evaluated by the rule-based heuristic trust engine."""

    __tablename__ = "hazards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    hazard_id: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(120), nullable=False)
    object_class: Mapped[str | None] = mapped_column(String(64), nullable=True)
    location: Mapped[str] = mapped_column(String(160), nullable=False)
    location_status: Mapped[str] = mapped_column(String(24), default="simulated", nullable=False)
    vehicle_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    session_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    tracking_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_type: Mapped[str] = mapped_column(String(32), default="simulated_vehicle", nullable=False)
    age_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    confidence: Mapped[int] = mapped_column(Integer, nullable=False)
    trust_score: Mapped[int] = mapped_column(Integer, nullable=False)
    trust_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    trust_factors_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status: Mapped[str] = mapped_column(String(48), nullable=False)
    risk_level: Mapped[int] = mapped_column(Integer, nullable=False)
    corroborating_reports: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    conflict_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    map_x: Mapped[float | None] = mapped_column(Float, nullable=True)
    map_y: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )


class HazardReport(Base):
    """Individual vehicle report linked to a hazard (primary, corroboration, duplicate, or conflict)."""

    __tablename__ = "hazard_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    report_id: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    hazard_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    vehicle_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(120), nullable=False)
    object_class: Mapped[str | None] = mapped_column(String(64), nullable=True)
    confidence: Mapped[int] = mapped_column(Integer, nullable=False)
    location: Mapped[str] = mapped_column(String(160), nullable=False)
    location_status: Mapped[str] = mapped_column(String(24), default="simulated", nullable=False)
    map_x: Mapped[float | None] = mapped_column(Float, nullable=True)
    map_y: Mapped[float | None] = mapped_column(Float, nullable=True)
    session_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tracking_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    report_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), default="simulated_vehicle", nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class HazardAuditEvent(Base):
    """Immutable lifecycle audit trail entry for a hazard."""

    __tablename__ = "hazard_audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    hazard_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    actor_vehicle_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    trust_score: Mapped[int] = mapped_column(Integer, nullable=False)
    status_before: Mapped[str | None] = mapped_column(String(48), nullable=True)
    status_after: Mapped[str] = mapped_column(String(48), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
