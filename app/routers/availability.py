"""Real-time availability endpoint."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import NotFoundError
from app.models import ServiceType
from app.schemas import AvailabilityResponse
from app.services.availability import check_availability
from app.time import add_minutes, as_utc_str, to_utc

router = APIRouter(prefix="/api/v1", tags=["availability"])


@router.get("/availability", response_model=AvailabilityResponse)
def get_availability(
    dealership_id: int = Query(..., description="Dealership to check"),
    service_type_id: int = Query(..., description="Requested service type"),
    start_time: datetime = Query(..., description="Desired start (RFC 3339)"),
    db: Session = Depends(get_db),
):
    service_type = db.get(ServiceType, service_type_id)
    if service_type is None:
        raise HTTPException(status_code=404, detail=f"Service type {service_type_id} not found")

    start = to_utc(start_time)
    end = add_minutes(start, service_type.duration_minutes)

    result = check_availability(db, dealership_id, service_type, start, end)

    return AvailabilityResponse(
        service_type_id=service_type.id,
        service_type_name=service_type.name,
        start_time=as_utc_str(start),
        end_time=as_utc_str(end),
        duration_minutes=service_type.duration_minutes,
        available_technicians=[t for t in result.technicians],
        available_service_bays=[b for b in result.bays],
        available=result.is_available,
    )
