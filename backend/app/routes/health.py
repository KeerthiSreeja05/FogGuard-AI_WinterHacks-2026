"""Health check endpoint."""

import os
from datetime import datetime, timezone

from fastapi import APIRouter

from app.database import check_db_health
from app.services.aws_config import aws_settings
from app.websocket.manager import manager

router = APIRouter(prefix="/api", tags=["Health"])


@router.get("/health")
def health_check() -> dict:
    """Return API, database, WebSocket, and optional AWS integration status."""
    db_ok = check_db_health()
    aws_summary = aws_settings.status_summary()
    aws_connected = bool(aws_summary["aws_enabled"] and aws_summary["boto3_installed"])
    return {
        "status": "ok" if db_ok else "degraded",
        "service": os.getenv("APP_NAME", "FogGuard AI Backend"),
        "version": os.getenv("APP_VERSION", "0.1.0"),
        "environment": os.getenv("ENVIRONMENT", "development"),
        "database": "connected" if db_ok else "error",
        "database_engine": aws_summary["database_engine"],
        "storage_mode": aws_summary["storage_mode"],
        "websocket_clients": manager.active_count,
        "telemetry_mode": "simulated",
        "ai_vision_connected": True,
        "aws_connected": aws_connected,
        "aws": aws_summary,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
