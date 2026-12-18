"""Visibility and fog analytics API routes."""

from datetime import datetime, timezone

from fastapi import APIRouter

from app.schemas.detection import VisibilityAnalyzeResponse
from app.services import fog_analyzer

router = APIRouter(prefix="/api", tags=["Visibility & Fog Analytics"])


@router.get("/visibility")
def get_visibility() -> dict:
    """Return current visibility baseline and analytics series.

    When an uploaded video/frame has been analyzed via OpenCV, includes the
    latest image-based fog summary while preserving the simulated series for
    unconnected dashboard telemetry.
    """
    latest = fog_analyzer.get_latest_analysis()
    return {
        "current_visibility_meters": 85,
        "fog_density": latest.fog_severity if latest.has_analyzed_media else "Dense Fog",
        "road_risk": (
            "High Risk"
            if (latest.has_analyzed_media and latest.fog_score >= 48) or not latest.has_analyzed_media
            else "Moderate Risk"
            if latest.fog_score >= 28
            else "Low Risk"
        ),
        "corridor": latest.filename if latest.has_analyzed_media and latest.filename else "I-84 East · Portland",
        "is_simulated": not latest.has_analyzed_media,
        "sensor_connected": False,
        "has_analyzed_media": latest.has_analyzed_media,
        "latest_fog_analysis": latest.model_dump(mode="json") if latest.has_analyzed_media else None,
        "note": (
            latest.image_based_estimate
            if latest.has_analyzed_media
            else "Simulated visibility baseline. Upload a road video or frame for OpenCV image-based fog estimation."
        ),
        "trends": {
            "Today": {
                "labels": ["00h", "03h", "06h", "09h", "12h", "15h", "18h", "21h"],
                "values": [210, 180, 160, 90, 110, 85, 92, 154],
            },
            "Last 7 days": {
                "labels": ["−6d", "−5d", "−4d", "−3d", "−2d", "−1d", "Today"],
                "values": [90, 105, 160, 175, 98, 69, 85],
            },
            "Last 30 days": {
                "labels": ["Week 1", "Week 2", "Week 3", "Week 4"],
                "values": [180, 230, 145, 85],
            },
        },
        "distribution_percentages": [50, 25, 17, 8],
        "historical_hazard_frequency": {
            "labels": ["Jan", "Feb", "Mar", "Apr", "May", "Jun"],
            "values": [13, 25, 18, 39, 22, 16],
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/visibility/analyze", response_model=VisibilityAnalyzeResponse)
def analyze_visibility_status() -> VisibilityAnalyzeResponse:
    """Return the latest OpenCV image-based fog analysis from uploaded media."""
    return fog_analyzer.get_latest_analysis()
