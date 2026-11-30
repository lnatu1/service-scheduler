"""Real-time availability checking.

The single most important business rule in the system: an appointment can only
be confirmed when **both** a service bay **and** a technician qualified for the
requested service type are free for the **entire** duration.

Two time intervals [a_start, a_end) and [b_start, b_end) overlap when::

    a_start < b_end and b_start < a_end

Cancelled appointments are excluded so they never block future bookings.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import Appointment, ServiceBay, ServiceType, Technician, technician_skills


@dataclass(frozen=True)
class Availability:
    service_type: ServiceType
    start_time: datetime
    end_time: datetime
    technicians: list[Technician]
    bays: list[ServiceBay]

    @property
    def is_available(self) -> bool:
        return bool(self.technicians) and bool(self.bays)


def _overlaps(start: datetime, end: datetime):
    return and_(Appointment.start_time < end, Appointment.end_time > start)


def _busy_technician_ids(db: Session, dealership_id: int, start: datetime, end: datetime) -> set[int]:
    rows = db.execute(
        select(Appointment.technician_id).where(
            Appointment.dealership_id == dealership_id,
            Appointment.status != "cancelled",
            _overlaps(start, end),
        )
    ).scalars()
    return set(rows)


def _busy_bay_ids(db: Session, dealership_id: int, start: datetime, end: datetime) -> set[int]:
    rows = db.execute(
        select(Appointment.service_bay_id).where(
            Appointment.dealership_id == dealership_id,
            Appointment.status != "cancelled",
            _overlaps(start, end),
        )
    ).scalars()
    return set(rows)


def check_availability(
    db: Session,
    dealership_id: int,
    service_type: ServiceType,
    start_time: datetime,
    end_time: datetime,
) -> Availability:
    """Return the qualified technicians and bays that are free for the window.

    Raises no errors — the caller decides how to handle an empty result.
    """
    qualified_technicians = db.execute(
        select(Technician)
        .join(technician_skills, Technician.id == technician_skills.c.technician_id)
        .where(
            Technician.dealership_id == dealership_id,
            technician_skills.c.service_type_id == service_type.id,
        )
    ).scalars().all()

    bays = db.execute(
        select(ServiceBay).where(ServiceBay.dealership_id == dealership_id)
    ).scalars().all()

    busy_techs = _busy_technician_ids(db, dealership_id, start_time, end_time)
    busy_bays = _busy_bay_ids(db, dealership_id, start_time, end_time)

    free_techs = [t for t in qualified_technicians if t.id not in busy_techs]
    free_bays = [b for b in bays if b.id not in busy_bays]

    return Availability(
        service_type=service_type,
        start_time=start_time,
        end_time=end_time,
        technicians=free_techs,
        bays=free_bays,
    )
