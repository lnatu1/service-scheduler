"""SQLAlchemy ORM models for the Unified Service Scheduler.

All timestamps are stored as naive UTC datetimes (see `app.time`). Keeping a
single canonical timezone avoids the classic bug of an appointment being
booked in one zone and read back in another.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Table,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.time import utcnow


class Base(DeclarativeBase):
    pass


# Many-to-many: which service types a technician is qualified to perform.
technician_skills = Table(
    "technician_skills",
    Base.metadata,
    Column(
        "technician_id",
        ForeignKey("technicians.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "service_type_id",
        ForeignKey("service_types.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class Dealership(Base):
    __tablename__ = "dealerships"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    address: Mapped[str] = mapped_column(String(255), default="")

    technicians: Mapped[list["Technician"]] = relationship(back_populates="dealership")
    service_bays: Mapped[list["ServiceBay"]] = relationship(back_populates="dealership")


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    phone: Mapped[str] = mapped_column(String(50), default="")

    vehicles: Mapped[list["Vehicle"]] = relationship(back_populates="customer")


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(primary_key=True)
    vin: Mapped[str] = mapped_column(String(17), unique=True, index=True)
    make: Mapped[str] = mapped_column(String(100))
    model: Mapped[str] = mapped_column(String(100))
    year: Mapped[int] = mapped_column(Integer)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)

    customer: Mapped["Customer"] = relationship(back_populates="vehicles")


class ServiceType(Base):
    __tablename__ = "service_types"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    duration_minutes: Mapped[int] = mapped_column(Integer)

    technicians: Mapped[list["Technician"]] = relationship(
        secondary=technician_skills, back_populates="skills"
    )


class Technician(Base):
    __tablename__ = "technicians"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    dealership_id: Mapped[int] = mapped_column(
        ForeignKey("dealerships.id"), index=True
    )

    dealership: Mapped["Dealership"] = relationship(back_populates="technicians")
    skills: Mapped[list["ServiceType"]] = relationship(
        secondary=technician_skills, back_populates="technicians"
    )


class ServiceBay(Base):
    __tablename__ = "service_bays"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    dealership_id: Mapped[int] = mapped_column(
        ForeignKey("dealerships.id"), index=True
    )

    dealership: Mapped["Dealership"] = relationship(back_populates="service_bays")


class Appointment(Base):
    __tablename__ = "appointments"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    dealership_id: Mapped[int] = mapped_column(
        ForeignKey("dealerships.id"), index=True
    )
    service_type_id: Mapped[int] = mapped_column(
        ForeignKey("service_types.id"), index=True
    )
    technician_id: Mapped[int] = mapped_column(
        ForeignKey("technicians.id"), index=True
    )
    service_bay_id: Mapped[int] = mapped_column(
        ForeignKey("service_bays.id"), index=True
    )

    start_time: Mapped[datetime] = mapped_column(DateTime, index=True)
    end_time: Mapped[datetime] = mapped_column(DateTime, index=True)
    # confirmed | cancelled
    status: Mapped[str] = mapped_column(String(20), default="confirmed", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    customer: Mapped["Customer"] = relationship()
    vehicle: Mapped["Vehicle"] = relationship()
    dealership: Mapped["Dealership"] = relationship()
    service_type: Mapped["ServiceType"] = relationship()
    technician: Mapped["Technician"] = relationship()
    service_bay: Mapped["ServiceBay"] = relationship()
