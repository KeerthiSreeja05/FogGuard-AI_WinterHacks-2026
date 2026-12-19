"""Hazard, collaborative reporting, lifecycle, and Trust Network API routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.hazard import (
    HazardAuditEventItem,
    HazardCorroborateRequest,
    HazardCreate,
    HazardExpireRequest,
    HazardResponse,
    TrustNetworkResponse,
)
from app.services import hazard_service
from app.services.cloudwatch_service import cloudwatch_service
from app.services.iot_service import iot_service
from app.websocket.manager import manager

router = APIRouter(prefix="/api", tags=["Hazards & Trust Network"])


async def _broadcast_events(events: list[tuple[str, dict]]) -> None:
    for event_name, payload in events:
        await manager.broadcast_json(event_name, payload)
        subtopic = "hazards/alerts" if event_name == "hazard_warning" else "hazards/events"
        iot_service.publish_event(subtopic, event_name, payload)
        if cloudwatch_service.enabled:
            trust_score = int(payload.get("trust_score", 0) or 0)
            risk_level = int(payload.get("risk_level", 0) or 0)
            cloudwatch_service.record_hazard_event(
                event_type=event_name,
                trust_score=trust_score,
                risk_level=risk_level,
            )


@router.get("/hazards", response_model=list[HazardResponse])
def list_hazards(
    status_filter: str | None = Query(default=None, alias="status"),
    risk_level: int | None = Query(default=None, ge=0, le=3),
    limit: int | None = Query(default=None, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[HazardResponse]:
    """Retrieve persisted road hazard reports with rule-based trust evaluations."""
    return hazard_service.list_hazards(
        db,
        status=status_filter,
        risk_level=risk_level,
        limit=limit,
    )


@router.post("/hazards/expire-stale")
async def expire_stale_hazards(
    payload: HazardExpireRequest | None = None,
    db: Session = Depends(get_db),
) -> dict:
    """Expire stale hazards past TTL and broadcast hazard_expired events."""
    req = payload or HazardExpireRequest()
    expired, ws_events = hazard_service.expire_stale_hazards(
        db,
        hazard_id=req.hazard_id,
        ttl_seconds=req.ttl_seconds,
        force_expire=req.force_expire,
    )
    await _broadcast_events(ws_events)
    return {
        "expired_count": len(expired),
        "expired_hazard_ids": [h.hazard_id for h in expired],
        "hazards": [h.model_dump(mode="json") for h in expired],
    }


@router.get("/hazards/{hazard_id}", response_model=HazardResponse)
def get_hazard(hazard_id: str, db: Session = Depends(get_db)) -> HazardResponse:
    """Retrieve a single hazard report, its vehicle reports, and its audit timeline."""
    hazard = hazard_service.get_hazard_by_id(db, hazard_id)
    if hazard is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Hazard '{hazard_id}' not found",
        )
    return hazard


@router.get("/hazards/{hazard_id}/timeline", response_model=list[HazardAuditEventItem])
def get_hazard_timeline(hazard_id: str, db: Session = Depends(get_db)) -> list[HazardAuditEventItem]:
    """Retrieve lifecycle audit events for a single hazard."""
    hazard = hazard_service.get_hazard_by_id(db, hazard_id)
    if hazard is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Hazard '{hazard_id}' not found",
        )
    return hazard.timeline


@router.post("/hazards", response_model=HazardResponse, status_code=status.HTTP_201_CREATED)
async def create_or_collaborate_hazard(
    payload: HazardCreate,
    db: Session = Depends(get_db),
) -> HazardResponse:
    """Ingest a primary, duplicate, corroborating, or conflicting hazard report."""
    try:
        hazard, ws_events = hazard_service.submit_hazard_report(db, payload)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    await _broadcast_events(ws_events)
    return hazard


@router.post("/hazards/report", response_model=HazardResponse, status_code=status.HTTP_201_CREATED)
async def submit_collaborative_report(
    payload: HazardCreate,
    db: Session = Depends(get_db),
) -> HazardResponse:
    """Explicit collaborative reporting endpoint (supports primary, duplicate, corroboration, conflict)."""
    return await create_or_collaborate_hazard(payload, db)


@router.post("/hazards/{hazard_id}/corroborate", response_model=HazardResponse)
async def corroborate_hazard(
    hazard_id: str,
    payload: HazardCorroborateRequest,
    db: Session = Depends(get_db),
) -> HazardResponse:
    """Submit an independent corroborating or conflicting vehicle observation for a hazard."""
    try:
        hazard, ws_events = hazard_service.corroborate_hazard(db, hazard_id, payload)
    except KeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    await _broadcast_events(ws_events)
    return hazard


@router.get("/trust-network", response_model=TrustNetworkResponse)
def get_trust_network(
    hazard_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> TrustNetworkResponse:
    """Return the transparent rule-based trust engine evaluation and timeline."""
    return hazard_service.get_trust_network_summary(db, hazard_id=hazard_id)
