"""Pydantic request and response schemas for FogGuard AI."""

from app.schemas.hazard import (
    HazardAuditEventItem,
    HazardCorroborateRequest,
    HazardCreate,
    HazardExpireRequest,
    HazardReportItem,
    HazardResponse,
    TrustEvaluation,
    TrustFactor,
    TrustNetworkResponse,
)
from app.schemas.vehicle import VehicleCreate, VehicleResponse

__all__ = [
    "HazardAuditEventItem",
    "HazardCorroborateRequest",
    "HazardCreate",
    "HazardExpireRequest",
    "HazardReportItem",
    "HazardResponse",
    "TrustEvaluation",
    "TrustFactor",
    "TrustNetworkResponse",
    "VehicleCreate",
    "VehicleResponse",
]
