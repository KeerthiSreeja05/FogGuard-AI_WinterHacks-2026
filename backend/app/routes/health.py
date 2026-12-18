"""Health check endpoint."""

import os
from datetime import datetime, timezone

from fastapi import APIRouter

from app.database import check_db_health
from app.websocket.manager import manager

router = APIRouter(prefix="/api", tags=["Health"])


@router.get("/health")
def health_check() -> dict:
    """Return API, SQLite database, and WebSocket connection status."""
    db_ok = check_db_health()
    return {
        "status": "ok" if db_ok else "degraded",
        "service": os.getenv("APP_NAME", "FogGuard AI Backend"),
        "version": os.getenv("APP_VERSION", "0.1.0"),
        "environment": os.getenv("ENVIRONMENT", "development"),
        "database": "connected" if db_ok else "error",
        "websocket_clients": manager.active_count,
        "telemetry_mode": "simulated",
        "ai_vision_connected": False,
        "aws_connected": False,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
