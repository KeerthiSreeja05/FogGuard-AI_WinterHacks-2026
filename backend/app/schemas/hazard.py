"""Pydantic schemas for hazard reports, collaborative lifecycle, and rule-based trust evaluation."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TrustFactor(BaseModel):
    """Single transparent criterion evaluated by the rule-based trust engine."""

    key: str
    label: str
    score: int = Field(ge=0, le=100)
    weight: float = Field(gt=0.0, le=1.0)
    weighted_contribution: float = Field(ge=0.0, le=100.0)
    rationale: str


class TrustEvaluation(BaseModel):
    """Full output from the rule-based heuristic trust engine."""

    score: int = Field(ge=0, le=100)
    status: str  # Pending | Corroborated | Rejected | Expired
    is_calibrated_probability: bool = False
    disclaimer: str = "Rule-based heuristic trust score (0-100), not a calibrated probability."
    factors: list[TrustFactor]
    explanation: str


class HazardReportItem(BaseModel):
    """Individual vehicle observation/report attached to a hazard."""

    model_config = ConfigDict(from_attributes=True)

    report_id: str
    hazard_id: str
    vehicle_id: str
    category: str
    object_class: str | None = None
    confidence: int
    location: str
    location_status: str
    map_x: float | None = None
    map_y: float | None = None
    session_id: str | None = None
    tracking_id: int | None = None
    report_kind: str
    source_type: str
    is_simulated: bool
    notes: str = ""
    reported_at: datetime


class HazardAuditEventItem(BaseModel):
    """Audit history entry recording hazard creation, corroboration, conflict, warning, or expiry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    hazard_id: str
    event_type: str
    actor_vehicle_id: str | None = None
    trust_score: int
    status_before: str | None = None
    status_after: str
    summary: str
    is_simulated: bool
    created_at: datetime


class HazardCreate(BaseModel):
    """Validated payload for ingesting a new or collaborative hazard report."""

    hazard_id: str | None = Field(default=None, max_length=32, description="Target or custom hazard ID")
    category: str = Field(min_length=2, max_length=120, examples=["Animal detected"])
    object_class: str | None = Field(default=None, max_length=64, examples=["car"])
    location: str | None = Field(default=None, max_length=160, examples=["I-84 East, Lloyd District"])
    location_status: Literal["provided", "simulated", "missing"] | None = None
    vehicle_id: str = Field(min_length=2, max_length=32, examples=["FG-101"])
    confidence: int = Field(ge=0, le=100, examples=[92])
    risk_level: int = Field(ge=0, le=3, description="0=Low, 1=Medium, 2=High, 3=Critical")
    age_seconds: int = Field(default=0, ge=0, le=86400)
    corroborating_reports: int = Field(default=0, ge=0, le=50)
    map_x: float | None = Field(default=None, ge=0.0, le=100.0, description="Schematic map X percentage (0-100)")
    map_y: float | None = Field(default=None, ge=0.0, le=100.0, description="Schematic map Y percentage (0-100)")
    session_id: str | None = Field(default=None, max_length=64)
    tracking_id: int | None = Field(default=None, ge=0)
    source_type: Literal["real_ai_detection", "simulated_vehicle", "hybrid"] = "simulated_vehicle"
    report_action: Literal["report", "corroborate", "conflict", "clear"] = "report"
    notes: str = Field(default="", max_length=400)
    is_simulated: bool = Field(default=True, description="Whether vehicle identity/telemetry is simulated")

    @field_validator("category", "vehicle_id")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned


class HazardCorroborateRequest(BaseModel):
    """Payload for an independent vehicle confirming or contesting a hazard."""

    vehicle_id: str = Field(min_length=2, max_length=32, examples=["FG-105"])
    confidence: int = Field(default=90, ge=0, le=100)
    category: str | None = Field(default=None, max_length=120)
    object_class: str | None = Field(default=None, max_length=64)
    location: str | None = Field(default=None, max_length=160)
    location_status: Literal["provided", "simulated", "missing"] | None = None
    map_x: float | None = Field(default=None, ge=0.0, le=100.0)
    map_y: float | None = Field(default=None, ge=0.0, le=100.0)
    session_id: str | None = Field(default=None, max_length=64)
    tracking_id: int | None = Field(default=None, ge=0)
    action: Literal["corroborate", "conflict", "clear"] = "corroborate"
    source_type: Literal["real_ai_detection", "simulated_vehicle"] = "simulated_vehicle"
    is_simulated: bool = True
    notes: str = Field(default="", max_length=400)

    @field_validator("vehicle_id")
    @classmethod
    def strip_vehicle(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("vehicle_id cannot be blank")
        return cleaned


class HazardExpireRequest(BaseModel):
    """Optional parameters for manual/test stale-hazard expiration sweep."""

    hazard_id: str | None = None
    ttl_seconds: int = Field(default=900, ge=1, le=86400)
    force_expire: bool = False


class HazardResponse(BaseModel):
    """Serialized hazard record returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    hazard_id: str
    category: str
    object_class: str | None = None
    location: str
    location_status: str
    vehicle_id: str
    corroborating_vehicles: list[str] = Field(default_factory=list)
    conflicting_vehicles: list[str] = Field(default_factory=list)
    session_id: str | None = None
    tracking_id: int | None = None
    source_type: str
    age_seconds: int
    confidence: int
    trust_score: int
    trust_explanation: str
    trust_factors: list[TrustFactor]
    status: str
    risk_level: int
    corroborating_reports: int
    duplicate_count: int = 0
    conflict_count: int = 0
    map_x: float | None = None
    map_y: float | None = None
    is_simulated: bool
    is_calibrated_probability: bool = False
    outcome: str | None = None
    warning_issued: bool = False
    reports: list[HazardReportItem] = Field(default_factory=list)
    timeline: list[HazardAuditEventItem] = Field(default_factory=list)
    expires_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TrustNetworkResponse(BaseModel):
    """Response for GET /api/trust-network summarizing the featured evaluation and pipeline."""

    featured_hazard_id: str
    featured_category: str
    featured_location: str
    location_status: str
    source_type: str
    reporting_vehicle: str
    corroborating_vehicle: str | None = None
    corroborating_vehicles: list[str] = Field(default_factory=list)
    conflicting_vehicles: list[str] = Field(default_factory=list)
    approaching_vehicle: str | None = None
    approaching_vehicles: list[str] = Field(default_factory=list)
    duplicate_count: int = 0
    conflict_count: int = 0
    evaluation: TrustEvaluation
    reports: list[HazardReportItem] = Field(default_factory=list)
    timeline: list[HazardAuditEventItem] = Field(default_factory=list)
    evaluated_hazards_count: int
    corroborated_hazards_count: int
    pending_hazards_count: int
    rejected_hazards_count: int
    expired_hazards_count: int
    is_simulated: bool = True
