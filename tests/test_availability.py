"""Unit tests for the core availability business rule."""
from __future__ import annotations

from datetime import datetime

from app.services.availability import check_availability
from app.time import add_minutes

from . import factories as f

START = datetime(2026, 12, 1, 10, 0)


def _avail(db, dealership, service_type, start, end):
    return check_availability(db, dealership.id, service_type, start, end)


def test_free_when_nothing_booked(db):
    dealership = f.make_dealership(db)
    oil = f.make_service_type(db, "Oil Change", 30)
    tech = f.make_technician(db, dealership, "Dave", skills=[oil])
    bay = f.make_bay(db, dealership, "Bay A")
    customer = f.make_customer(db)
    vehicle = f.make_vehicle(db, customer)

    avail = _avail(db, dealership, oil, START, add_minutes(START, 30))

    assert [t.id for t in avail.technicians] == [tech.id]
    assert [b.id for b in avail.bays] == [bay.id]
    assert avail.is_available is True


def test_busy_during_overlapping_window(db):
    dealership = f.make_dealership(db)
    oil = f.make_service_type(db, "Oil Change", 30)
    tech = f.make_technician(db, dealership, "Dave", skills=[oil])
    bay = f.make_bay(db, dealership, "Bay A")
    customer = f.make_customer(db)
    vehicle = f.make_vehicle(db, customer)

    # Existing booking 10:00-10:30
    f.make_appointment(
        db, dealership=dealership, service_type=oil, technician=tech,
        bay=bay, customer=customer, vehicle=vehicle, start=START,
    )

    # Overlapping query 10:15-10:45 -> both busy
    avail = _avail(db, dealership, oil, add_minutes(START, 15), add_minutes(START, 45))
    assert avail.technicians == []
    assert avail.bays == []
    assert avail.is_available is False


def test_back_to_back_booking_is_allowed_half_open_interval(db):
    dealership = f.make_dealership(db)
    oil = f.make_service_type(db, "Oil Change", 30)
    tech = f.make_technician(db, dealership, "Dave", skills=[oil])
    bay = f.make_bay(db, dealership, "Bay A")
    customer = f.make_customer(db)
    vehicle = f.make_vehicle(db, customer)

    # Booking 10:00-10:30; a new one at 10:30 must NOT overlap (half-open).
    f.make_appointment(
        db, dealership=dealership, service_type=oil, technician=tech,
        bay=bay, customer=customer, vehicle=vehicle, start=START,
    )

    avail = _avail(db, dealership, oil, add_minutes(START, 30), add_minutes(START, 60))
    assert avail.is_available is True


def test_unqualified_technician_is_excluded(db):
    dealership = f.make_dealership(db)
    oil = f.make_service_type(db, "Oil Change", 30)
    brakes = f.make_service_type(db, "Brake Replacement", 60)
    tech = f.make_technician(db, dealership, "Dave", skills=[oil])
    f.make_bay(db, dealership, "Bay A")

    avail = _avail(db, dealership, brakes, START, add_minutes(START, 60))

    assert [t.id for t in avail.technicians] == []  # tech lacks the brake skill
    assert avail.is_available is False


def test_cancelled_appointment_does_not_block(db):
    dealership = f.make_dealership(db)
    oil = f.make_service_type(db, "Oil Change", 30)
    tech = f.make_technician(db, dealership, "Dave", skills=[oil])
    bay = f.make_bay(db, dealership, "Bay A")
    customer = f.make_customer(db)
    vehicle = f.make_vehicle(db, customer)

    f.make_appointment(
        db, dealership=dealership, service_type=oil, technician=tech,
        bay=bay, customer=customer, vehicle=vehicle, start=START,
        status="cancelled",
    )

    avail = _avail(db, dealership, oil, START, add_minutes(START, 30))
    assert avail.is_available is True


def test_only_bays_at_requested_dealership_considered(db):
    d1 = f.make_dealership(db, "Dealership 1")
    d2 = f.make_dealership(db, "Dealership 2")
    oil = f.make_service_type(db, "Oil Change", 30)
    tech = f.make_technician(db, d1, "Dave", skills=[oil])
    bay = f.make_bay(db, d2, "Other dealership bay")

    avail = _avail(db, d1, oil, START, add_minutes(START, 30))

    assert [b.id for b in avail.bays] == []  # d2's bay is not at d1
    assert avail.is_available is False
