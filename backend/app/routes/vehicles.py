"""Fleet vehicle API routes."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.vehicle import VehicleCreate, VehicleResponse
from app.services import vehicle_service
from app.websocket.manager import manager

router = APIRouter(prefix="/api", tags=["Vehicles"])


@router.get("/vehicles", response_model=list[VehicleResponse])
def list_vehicles(
    online: bool | None = Query(default=None),
    risk_level: int | None = Query(default=None, ge=0, le=3),
    db: Session = Depends(get_db),
) -> list[VehicleResponse]:
    """Retrieve simulated/connected fleet vehicles."""
    return vehicle_service.list_vehicles(db, online=online, risk_level=risk_level)


@router.post("/vehicles", response_model=VehicleResponse, status_code=status.HTTP_201_CREATED)
async def create_or_update_vehicle(
    payload: VehicleCreate,
    response: Response,
    db: Session = Depends(get_db),
) -> VehicleResponse:
    """Register or update a vehicle telemetry record and broadcast over WebSocket."""
    vehicle, created = vehicle_service.upsert_vehicle(db, payload)
    if not created:
        response.status_code = status.HTTP_200_OK
    await manager.broadcast_json(
        "vehicle_created" if created else "vehicle_updated",
        vehicle.model_dump(mode="json"),
    )
    return vehicle
