"""FastAPI application entrypoint for FogGuard AI backend."""

import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.database import SessionLocal, init_db
from app.routes import alerts, detection, hazards, health, vehicles, visibility
from app.services.hazard_service import seed_hazards_if_empty
from app.services.vehicle_service import seed_vehicles_if_empty
from app.websocket.manager import manager

load_dotenv()


def _parse_cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "http://localhost:8443,http://127.0.0.1:8443")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema and seed initial simulated baseline records."""
    init_db()
    db = SessionLocal()
    try:
        seed_vehicles_if_empty(db)
        seed_hazards_if_empty(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="FogGuard AI Backend",
    description=(
        "Predictive, collaborative road intelligence backend foundation for low-visibility "
        "conditions. Provides SQLite persistence, a transparent rule-based heuristic trust "
        "engine, and live WebSocket event broadcasting."
    ),
    version=os.getenv("APP_VERSION", "0.1.0"),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(hazards.router)
app.include_router(vehicles.router)
app.include_router(visibility.router)
app.include_router(alerts.router)
app.include_router(detection.router)


@app.websocket("/ws/live")
async def websocket_live(websocket: WebSocket) -> None:
    """Real-time WebSocket stream for hazard and vehicle events."""
    await manager.connect(websocket)
    await manager.send_personal_json(
        websocket,
        {
            "event": "connection_established",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": {
                "message": "Connected to FogGuard AI live stream",
                "telemetry_mode": "simulated",
                "active_clients": manager.active_count,
            },
        },
    )
    try:
        while True:
            incoming = await websocket.receive_text()
            if incoming.strip().lower() == "ping":
                await manager.send_personal_json(
                    websocket,
                    {
                        "event": "pong",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "data": {"active_clients": manager.active_count},
                    },
                )
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception:
        manager.disconnect(websocket)
