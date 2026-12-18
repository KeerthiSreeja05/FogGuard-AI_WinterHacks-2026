"""Pydantic schemas for connected/simulated fleet vehicles."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class VehicleCreate(BaseModel):
    """Validated payload for registering or updating a vehicle telemetry record."""

    vehicle_id: str = Field(min_length=2, max_length=32, examples=["FG-101"])
    location: str = Field(min_length=2, max_length=160, examples=["I-84 East, Lloyd District"])
    speed_kmh: int = Field(ge=0, le=250, examples=[68])
    risk_level: int = Field(default=0, ge=0, le=3, description="0=Low, 1=Medium, 2=High, 3=Critical")
    online: bool = True
    notified: bool = False
    last_contact_age_seconds: int = Field(default=2, ge=0, le=86400)
    map_x: float | None = Field(default=None, ge=0.0, le=100.0)
    map_y: float | None = Field(default=None, ge=0.0, le=100.0)
    heading_deg: float | None = Field(default=None, ge=0.0, le=360.0)
    is_simulated: bool = Field(default=True, description="Explicitly marks simulated fleet telemetry")

    @field_validator("vehicle_id", "location")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned


class VehicleResponse(BaseModel):
    """Serialized vehicle record returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    vehicle_id: str
    location: str
    speed_kmh: int
    risk_level: int
    online: bool
    notified: bool
    last_contact_age_seconds: int
    map_x: float | None = None
    map_y: float | None = None
    heading_deg: float | None = None
    is_simulated: bool
    telemetry_label: str = "Simulated telemetry"
    updated_at: datetime
