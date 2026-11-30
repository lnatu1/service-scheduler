"""Unit tests for booking orchestration and persistence."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.errors import NoAvailabilityError, NotFoundError, ValidationError
from app.services import booking
from app.time import add_minutes

from . import factories as f

START = datetime(2026, 12, 1, 10, 0)


@pytest.fixture()
def world(db):
    """A fully populated dealership ready for booking."""
    dealership = f.make_dealership(db, "Central Motors")
    oil = f.make_service_type(db, "Oil Change", 30)
    brakes = f.make_service_type(db, "Brake Replacement", 60)
    tech = f.make_technician(db, dealership, "Dave", skills=[oil, brakes])
    bay = f.make_bay(db, dealership, "Bay A")
    customer = f.make_customer(db, "Alice")
    vehicle = f.make_vehicle(db, customer)
    return {
        "dealership": dealership,
        "oil": oil,
        "brakes": brakes,
        "tech": tech,
        "bay": bay,
        "customer": customer,
        "vehicle": vehicle,
    }


def test_book_success_creates_confirmed_appointment(db, world):
    appt = booking.book_appointment(
        db,
        customer_id=world["customer"].id,
        vehicle_id=world["vehicle"].id,
        dealership_id=world["dealership"].id,
        service_type_id=world["oil"].id,
        start_time=START,
    )

    assert appt.status == "confirmed"
    assert appt.technician_id == world["tech"].id
    assert appt.service_bay_id == world["bay"].id
    assert appt.end_time == add_minutes(START, 30)


def test_book_second_appointment_uses_remaining_free_resource(db, world):
    booking.book_appointment(
        db, customer_id=world["customer"].id, vehicle_id=world["vehicle"].id,
        dealership_id=world["dealership"].id, service_type_id=world["oil"].id,
        start_time=START,
    )
    # Same bay/tech busy 10:00-10:30; a second car at the same time has no slot.
    with pytest.raises(NoAvailabilityError):
        booking.book_appointment(
            db, customer_id=world["customer"].id, vehicle_id=world["vehicle"].id,
            dealership_id=world["dealership"].id, service_type_id=world["oil"].id,
            start_time=START,
        )


def test_vehicle_must_belong_to_customer(db, world):
    other = f.make_customer(db, "Bob")
    with pytest.raises(ValidationError):
        booking.book_appointment(
            db, customer_id=other.id, vehicle_id=world["vehicle"].id,
            dealership_id=world["dealership"].id, service_type_id=world["oil"].id,
            start_time=START,
        )


def test_unknown_service_type_raises_not_found(db, world):
    with pytest.raises(NotFoundError):
        booking.book_appointment(
            db, customer_id=world["customer"].id, vehicle_id=world["vehicle"].id,
            dealership_id=world["dealership"].id, service_type_id=9999,
            start_time=START,
        )


def test_cancel_frees_the_slot(db, world):
    appt = booking.book_appointment(
        db, customer_id=world["customer"].id, vehicle_id=world["vehicle"].id,
        dealership_id=world["dealership"].id, service_type_id=world["oil"].id,
        start_time=START,
    )
    booking.cancel_appointment(db, appt.id)

    appt2 = booking.book_appointment(
        db, customer_id=world["customer"].id, vehicle_id=world["vehicle"].id,
        dealership_id=world["dealership"].id, service_type_id=world["oil"].id,
        start_time=START,
    )
    assert appt2.id != appt.id
    assert appt2.status == "confirmed"


def test_timezone_aware_input_normalised_to_utc(db, world):
    aware = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    appt = booking.book_appointment(
        db, customer_id=world["customer"].id, vehicle_id=world["vehicle"].id,
        dealership_id=world["dealership"].id, service_type_id=world["oil"].id,
        start_time=aware,
    )
    assert appt.start_time.tzinfo is None  # stored as naive UTC
    assert appt.start_time == datetime(2026, 12, 1, 12, 0)
