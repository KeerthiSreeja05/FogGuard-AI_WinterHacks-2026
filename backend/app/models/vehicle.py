"""SQLAlchemy model for connected fleet vehicles."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Vehicle(Base):
    """Persisted fleet vehicle status and simulated road telemetry."""

    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    location: Mapped[str] = mapped_column(String(160), nullable=False)
    speed_kmh: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    risk_level: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    online: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_contact_age_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    map_x: Mapped[float | None] = mapped_column(Float, nullable=True)
    map_y: Mapped[float | None] = mapped_column(Float, nullable=True)
    heading_deg: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
