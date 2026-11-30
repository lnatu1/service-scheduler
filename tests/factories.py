"""Lightweight object factories to keep tests readable."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import (
    Appointment,
    Customer,
    Dealership,
    ServiceBay,
    ServiceType,
    Technician,
    Vehicle,
)
from app.time import add_minutes, utcnow

_counter = {"n": 0}


def _next() -> int:
    _counter["n"] += 1
    return _counter["n"]


def make_service_type(db: Session, name: str = "Oil Change", minutes: int = 30) -> ServiceType:
    st = ServiceType(name=f"{name}", duration_minutes=minutes)
    db.add(st)
    db.commit()
    db.refresh(st)
    return st


def make_dealership(db: Session, name: str = "Central Motors") -> Dealership:
    d = Dealership(name=name, address="1 Main St")
    db.add(d)
    db.commit()
    db.refresh(d)
    return d


def make_technician(db: Session, dealership: Dealership, name: str = "Tech", skills: list[ServiceType] | None = None) -> Technician:
    t = Technician(name=name, dealership_id=dealership.id)
    if skills:
        t.skills = skills
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


def make_bay(db: Session, dealership: Dealership, name: str = "Bay 1") -> ServiceBay:
    b = ServiceBay(name=name, dealership_id=dealership.id)
    db.add(b)
    db.commit()
    db.refresh(b)
    return b


def make_customer(db: Session, name: str = "Alice", email: str | None = None) -> Customer:
    email = email or f"alice{_next()}@example.com"
    c = Customer(name=name, email=email, phone="555-0000")
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


def make_vehicle(db: Session, customer: Customer, vin: str | None = None) -> Vehicle:
    vin = vin or f"VIN{_next():013d}"
    v = Vehicle(vin=vin, make="Honda", model="Civic", year=2020, customer_id=customer.id)
    db.add(v)
    db.commit()
    db.refresh(v)
    return v


def make_appointment(
    db: Session,
    *,
    dealership: Dealership,
    service_type: ServiceType,
    technician: Technician,
    bay: ServiceBay,
    customer: Customer,
    vehicle: Vehicle,
    start: datetime,
    status: str = "confirmed",
) -> Appointment:
    a = Appointment(
        customer_id=customer.id,
        vehicle_id=vehicle.id,
        dealership_id=dealership.id,
        service_type_id=service_type.id,
        technician_id=technician.id,
        service_bay_id=bay.id,
        start_time=start,
        end_time=add_minutes(start, service_type.duration_minutes),
        status=status,
    )
    db.add(a)
    db.commit()
    db.refresh(a)
    return a
