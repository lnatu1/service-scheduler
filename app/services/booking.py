"""Appointment booking orchestration.

Wraps availability checking, resource assignment, and persistence in a single
transaction. On a real multi-writer database (PostgreSQL) we would take
``SELECT ... FOR UPDATE`` locks on the chosen technician/bay rows to make the
check-then-insert race-free; SQLite serialises writers, so the same
transactional pattern is already safe for this single-process deployment.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.errors import NoAvailabilityError, NotFoundError, ValidationError
from app.models import Appointment, Customer, Dealership, ServiceType, Technician, Vehicle
from app.services.availability import check_availability
from app.time import add_minutes, to_utc


def _get_or_404(db: Session, model, model_id: int, label: str):
    obj = db.get(model, model_id)
    if obj is None:
        raise NotFoundError(f"{label} {model_id} not found")
    return obj


def book_appointment(
    db: Session,
    *,
    customer_id: int,
    vehicle_id: int,
    dealership_id: int,
    service_type_id: int,
    start_time: datetime,
) -> Appointment:
    # 1. Resolve and validate all references.
    customer = _get_or_404(db, Customer, customer_id, "Customer")
    vehicle = _get_or_404(db, Vehicle, vehicle_id, "Vehicle")
    dealership = _get_or_404(db, Dealership, dealership_id, "Dealership")
    service_type = _get_or_404(db, ServiceType, service_type_id, "Service type")

    if vehicle.customer_id != customer_id:
        raise ValidationError(
            f"Vehicle {vehicle_id} does not belong to customer {customer_id}"
        )

    start = to_utc(start_time)
    end = add_minutes(start, service_type.duration_minutes)

    # 2. Availability check: a qualified technician AND a free bay, full window.
    availability = check_availability(
        db, dealership_id, service_type, start, end
    )

    # 3. Assign deterministically (first free technician and bay). A scheduler
    #    in production might rank by utilisation or technician seniority here.
    if not availability.is_available:
        raise NoAvailabilityError(
            "No availability: "
            f"qualified technicians free={len(availability.technicians)}, "
            f"bays free={len(availability.bays)}"
        )
    technician = availability.technicians[0]
    bay = availability.bays[0]

    # 4. Persist the confirmed appointment record.
    appointment = Appointment(
        customer_id=customer.id,
        vehicle_id=vehicle.id,
        dealership_id=dealership.id,
        service_type_id=service_type.id,
        technician_id=technician.id,
        service_bay_id=bay.id,
        start_time=start,
        end_time=end,
        status="confirmed",
    )
    db.add(appointment)
    db.commit()
    db.refresh(appointment)

    return appointment


def cancel_appointment(db: Session, appointment_id: int) -> Appointment:
    appointment = _get_or_404(db, Appointment, appointment_id, "Appointment")
    if appointment.status == "cancelled":
        return appointment
    appointment.status = "cancelled"
    db.commit()
    db.refresh(appointment)
    return appointment


def list_appointments(
    db: Session,
    *,
    dealership_id: int | None = None,
    technician_id: int | None = None,
    status: str | None = None,
) -> list[Appointment]:
    stmt = select(Appointment).options(
        selectinload(Appointment.customer),
        selectinload(Appointment.vehicle),
        selectinload(Appointment.dealership),
        selectinload(Appointment.service_type),
        selectinload(Appointment.technician).selectinload(Technician.skills),
        selectinload(Appointment.service_bay),
    )
    if dealership_id is not None:
        stmt = stmt.where(Appointment.dealership_id == dealership_id)
    if technician_id is not None:
        stmt = stmt.where(Appointment.technician_id == technician_id)
    if status is not None:
        stmt = stmt.where(Appointment.status == status)
    return list(db.execute(stmt.order_by(Appointment.start_time)).scalars().all())
