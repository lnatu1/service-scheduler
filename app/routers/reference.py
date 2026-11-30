"""Read-only reference data endpoints (dealerships, service types, staff)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.models import Customer, Dealership, ServiceBay, ServiceType, Technician, Vehicle
from app.schemas import (
    CustomerRead,
    DealershipRead,
    ServiceBayRead,
    ServiceTypeRead,
    TechnicianRead,
    VehicleRead,
)

router = APIRouter(prefix="/api/v1", tags=["reference"])


@router.get("/dealerships", response_model=list[DealershipRead])
def list_dealerships(db: Session = Depends(get_db)):
    return db.execute(select(Dealership).order_by(Dealership.id)).scalars().all()


@router.get("/service-types", response_model=list[ServiceTypeRead])
def list_service_types(db: Session = Depends(get_db)):
    return db.execute(select(ServiceType).order_by(ServiceType.id)).scalars().all()


@router.get("/technicians", response_model=list[TechnicianRead])
def list_technicians(dealership_id: int | None = None, db: Session = Depends(get_db)):
    stmt = select(Technician).options(selectinload(Technician.skills))
    if dealership_id is not None:
        stmt = stmt.where(Technician.dealership_id == dealership_id)
    return db.execute(stmt.order_by(Technician.id)).scalars().all()


@router.get("/service-bays", response_model=list[ServiceBayRead])
def list_service_bays(dealership_id: int | None = None, db: Session = Depends(get_db)):
    stmt = select(ServiceBay)
    if dealership_id is not None:
        stmt = stmt.where(ServiceBay.dealership_id == dealership_id)
    return db.execute(stmt.order_by(ServiceBay.id)).scalars().all()


@router.get("/customers", response_model=list[CustomerRead])
def list_customers(db: Session = Depends(get_db)):
    stmt = select(Customer).options(selectinload(Customer.vehicles))
    return db.execute(stmt.order_by(Customer.id)).scalars().all()


@router.get("/vehicles", response_model=list[VehicleRead])
def list_vehicles(customer_id: int | None = None, db: Session = Depends(get_db)):
    stmt = select(Vehicle)
    if customer_id is not None:
        stmt = stmt.where(Vehicle.customer_id == customer_id)
    return db.execute(stmt.order_by(Vehicle.id)).scalars().all()
