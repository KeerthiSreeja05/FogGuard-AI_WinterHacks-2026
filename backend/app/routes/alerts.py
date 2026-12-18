"""Alerts API routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.alert import Alert

router = APIRouter(prefix="/api", tags=["Alerts"])


class AlertReviewUpdate(BaseModel):
    reviewed: bool


@router.get("/alerts")
def list_alerts(
    reviewed: bool | None = Query(default=None),
    severity: int | None = Query(default=None, ge=0, le=3),
    db: Session = Depends(get_db),
) -> list[dict]:
    """List persisted driver/operator alerts with optional review/severity filters."""
    stmt = select(Alert).order_by(Alert.id.asc())
    if reviewed is not None:
        stmt = stmt.where(Alert.reviewed == reviewed)
    if severity is not None:
        stmt = stmt.where(Alert.severity == severity)

    rows = db.scalars(stmt).all()
    return [
        {
            "alert_id": a.alert_id,
            "hazard_id": a.hazard_id,
            "title": a.title,
            "location": a.location,
            "source_vehicle": a.source_vehicle,
            "severity": a.severity,
            "trust_score": a.trust_score,
            "delivery_status": a.delivery_status,
            "reviewed": a.reviewed,
            "is_simulated": a.is_simulated,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


@router.patch("/alerts/{hazard_id}/review")
def update_alert_review(
    hazard_id: str,
    payload: AlertReviewUpdate,
    db: Session = Depends(get_db),
) -> dict:
    """Persist operator review status for an alert by hazard_id."""
    alert = db.scalar(select(Alert).where(Alert.hazard_id == hazard_id))
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert for hazard '{hazard_id}' not found",
        )
    alert.reviewed = payload.reviewed
    db.commit()
    db.refresh(alert)
    return {
        "alert_id": alert.alert_id,
        "hazard_id": alert.hazard_id,
        "reviewed": alert.reviewed,
    }
