"""Database and domain operations for fleet vehicles."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.vehicle import Vehicle
from app.schemas.vehicle import VehicleCreate, VehicleResponse

SEED_LOCATIONS = [
    "I-84 East, Lloyd District",
    "I-405 North, Pearl District",
    "I-5 South, South Waterfront",
    "SE Belmont St",
    "US-26, Sunset Hwy",
    "NE Broadway",
    "SW Market St",
    "I-84, Hollywood",
]

SEED_MAP_POSITIONS = [
    (58.0, 40.0, 72.0),
    (28.0, 53.0, 177.0),
    (51.0, 56.0, 158.0),
    (76.0, 42.0, 96.0),
    (40.0, 49.0, 110.0),
    (48.0, 23.0, 162.0),
    (85.0, 76.0, 90.0),
    (36.0, 76.0, 21.0),
    (14.0, 42.0, 110.0),
    (65.0, 16.0, 90.0),
    (61.0, 86.0, 150.0),
    (92.0, 54.0, 110.0),
]

SEED_RISKS = [2, 1, 3, 0, 1, 0]


def seed_vehicles_if_empty(db: Session) -> None:
    """Populate initial simulated fleet vehicles when the table is empty."""
    existing = db.scalar(select(Vehicle.id).limit(1))
    if existing is not None:
        return

    for i in range(26):
        pos = SEED_MAP_POSITIONS[i] if i < len(SEED_MAP_POSITIONS) else None
        online = i < 24
        db.add(
            Vehicle(
                vehicle_id=f"FG-{101 + i}",
                location=SEED_LOCATIONS[i % len(SEED_LOCATIONS)],
                speed_kmh=0 if not online else 35 + ((i * 17) % 55),
                risk_level=SEED_RISKS[i % len(SEED_RISKS)],
                online=online,
                notified=i < 6,
                last_contact_age_seconds=2 + (i % 9) if online else 3600,
                map_x=pos[0] if pos else None,
                map_y=pos[1] if pos else None,
                heading_deg=pos[2] if pos else None,
                is_simulated=True,
            )
        )
    db.commit()


def list_vehicles(
    db: Session,
    *,
    online: bool | None = None,
    risk_level: int | None = None,
) -> list[VehicleResponse]:
    """Retrieve fleet vehicles with optional online/risk filters."""
    stmt = select(Vehicle).order_by(Vehicle.vehicle_id.asc())
    if online is not None:
        stmt = stmt.where(Vehicle.online == online)
    if risk_level is not None:
        stmt = stmt.where(Vehicle.risk_level == risk_level)

    rows = db.scalars(stmt).all()
    return [VehicleResponse.model_validate(row) for row in rows]


def upsert_vehicle(db: Session, payload: VehicleCreate) -> tuple[VehicleResponse, bool]:
    """Create or update a fleet vehicle record. Returns (response, created)."""
    existing = db.scalar(select(Vehicle).where(Vehicle.vehicle_id == payload.vehicle_id))
    now = datetime.now(timezone.utc)

    if existing is None:
        vehicle = Vehicle(
            vehicle_id=payload.vehicle_id,
            location=payload.location,
            speed_kmh=payload.speed_kmh,
            risk_level=payload.risk_level,
            online=payload.online,
            notified=payload.notified,
            last_contact_age_seconds=payload.last_contact_age_seconds,
            map_x=payload.map_x,
            map_y=payload.map_y,
            heading_deg=payload.heading_deg,
            is_simulated=payload.is_simulated,
            updated_at=now,
        )
        db.add(vehicle)
        db.commit()
        db.refresh(vehicle)
        return VehicleResponse.model_validate(vehicle), True

    existing.location = payload.location
    existing.speed_kmh = payload.speed_kmh
    existing.risk_level = payload.risk_level
    existing.online = payload.online
    existing.notified = payload.notified
    existing.last_contact_age_seconds = payload.last_contact_age_seconds
    if payload.map_x is not None:
        existing.map_x = payload.map_x
    if payload.map_y is not None:
        existing.map_y = payload.map_y
    if payload.heading_deg is not None:
        existing.heading_deg = payload.heading_deg
    existing.is_simulated = payload.is_simulated
    existing.updated_at = now
    db.commit()
    db.refresh(existing)
    return VehicleResponse.model_validate(existing), False
