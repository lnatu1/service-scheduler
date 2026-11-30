"""Pydantic schemas: the public API contract (request/response shapes)."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_serializer

from app.time import as_utc_str


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Reference data ---------------------------------------------------------
class DealershipRead(ORMModel):
    id: int
    name: str
    address: str


class CustomerRead(ORMModel):
    id: int
    name: str
    email: str
    phone: str
    vehicles: list["VehicleRead"] = Field(default_factory=list)


class VehicleRead(ORMModel):
    id: int
    vin: str
    make: str
    model: str
    year: int
    customer_id: int


class ServiceTypeRead(ORMModel):
    id: int
    name: str
    duration_minutes: int


class TechnicianRead(ORMModel):
    id: int
    name: str
    dealership_id: int
    skills: list[ServiceTypeRead] = Field(default_factory=list)


class ServiceBayRead(ORMModel):
    id: int
    name: str
    dealership_id: int


# --- Availability -----------------------------------------------------------
class AvailabilityResponse(BaseModel):
    service_type_id: int
    service_type_name: str
    start_time: str
    end_time: str
    duration_minutes: int
    available_technicians: list[TechnicianRead]
    available_service_bays: list[ServiceBayRead]
    available: bool


# --- Appointments -----------------------------------------------------------
class AppointmentCreate(BaseModel):
    customer_id: int
    vehicle_id: int
    dealership_id: int
    service_type_id: int
    # RFC 3339. Offset optional; stored and returned in UTC.
    start_time: datetime


class AppointmentRead(ORMModel):
    id: int
    customer: CustomerRead
    vehicle: VehicleRead
    dealership: DealershipRead
    service_type: ServiceTypeRead
    technician: TechnicianRead
    service_bay: ServiceBayRead
    start_time: datetime
    end_time: datetime
    status: str

    @field_serializer("start_time", "end_time")
    def _serialize_time(self, value: datetime) -> str:
        # Always emit UTC ISO-8601 with a Z suffix (stable, unambiguous contract).
        return as_utc_str(value)
