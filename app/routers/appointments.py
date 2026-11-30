"""Appointment endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.errors import DomainError
from app.models import Appointment, Technician
from app.schemas import AppointmentCreate, AppointmentRead
from app.services import booking

router = APIRouter(prefix="/api/v1", tags=["appointments"])


def _load_appointment(db: Session, appointment_id: int) -> Appointment:
    appointment = db.get(
        Appointment,
        appointment_id,
        options=[
            selectinload(Appointment.customer),
            selectinload(Appointment.vehicle),
            selectinload(Appointment.dealership),
            selectinload(Appointment.service_type),
            selectinload(Appointment.technician).selectinload(Technician.skills),
            selectinload(Appointment.service_bay),
        ],
    )
    if appointment is None:
        raise HTTPException(status_code=404, detail=f"Appointment {appointment_id} not found")
    return appointment


@router.post(
    "/appointments",
    response_model=AppointmentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_appointment(payload: AppointmentCreate, db: Session = Depends(get_db)):
    try:
        appointment = booking.book_appointment(
            db,
            customer_id=payload.customer_id,
            vehicle_id=payload.vehicle_id,
            dealership_id=payload.dealership_id,
            service_type_id=payload.service_type_id,
            start_time=payload.start_time,
        )
    except DomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    return _load_appointment(db, appointment.id)


@router.get("/appointments", response_model=list[AppointmentRead])
def list_appointments(
    dealership_id: int | None = None,
    technician_id: int | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
):
    return booking.list_appointments(
        db, dealership_id=dealership_id, technician_id=technician_id, status=status_filter
    )


@router.get("/appointments/{appointment_id}", response_model=AppointmentRead)
def get_appointment(appointment_id: int, db: Session = Depends(get_db)):
    return _load_appointment(db, appointment_id)


@router.post("/appointments/{appointment_id}/cancel", response_model=AppointmentRead)
def cancel_appointment(appointment_id: int, db: Session = Depends(get_db)):
    appointment = booking.cancel_appointment(db, appointment_id)
    return _load_appointment(db, appointment.id)
