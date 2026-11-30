"""Idempotent seed data for local development and demos.

Run with:  python -m app.seed
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.db import SessionLocal, engine
from app.models import (
    Base,
    Customer,
    Dealership,
    ServiceBay,
    ServiceType,
    Technician,
    Vehicle,
)

NOW = datetime.now(timezone.utc).replace(tzinfo=None)


def _iso(days: int, hour: int, minute: int = 0) -> datetime:
    return NOW + timedelta(days=days) + timedelta(hours=hour, minutes=minute)


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.execute(select(Dealership)).first() is not None:
            print("Database already seeded — skipping.")
            return

        # Service types ------------------------------------------------------
        services = {
            "oil_change": ServiceType(name="Oil Change", duration_minutes=30),
            "brake_replacement": ServiceType(name="Brake Replacement", duration_minutes=60),
            "tire_rotation": ServiceType(name="Tire Rotation", duration_minutes=45),
            "full_service": ServiceType(name="Full Service", duration_minutes=120),
            "diagnostics": ServiceType(name="Diagnostics", duration_minutes=60),
        }
        db.add_all(services.values())
        db.flush()

        # Dealerships --------------------------------------------------------
        central = Dealership(name="Central Motors", address="1 Main Street")
        lakeside = Dealership(name="Lakeside Autos", address="9 Lake Road")
        db.add_all([central, lakeside])
        db.flush()

        # Customers + vehicles ----------------------------------------------
        alice = Customer(name="Alice Johnson", email="alice@example.com", phone="555-0101")
        bob = Customer(name="Bob Smith", email="bob@example.com", phone="555-0102")
        db.add_all([alice, bob])
        db.flush()

        db.add_all(
            [
                Vehicle(vin="1HGBH41JXMN109186", make="Honda", model="Civic", year=2020, customer_id=alice.id),
                Vehicle(vin="5YJ3E1EA7KF317469", make="Tesla", model="Model 3", year=2021, customer_id=alice.id),
                Vehicle(vin="2T1BURHE0JC961234", make="Toyota", model="Corolla", year=2019, customer_id=bob.id),
            ]
        )

        # Technicians + skills ----------------------------------------------
        tech1 = Technician(name="Dave Chen", dealership_id=central.id)
        tech2 = Technician(name="Maria Lopez", dealership_id=central.id)
        tech3 = Technician(name="Sam Patel", dealership_id=lakeside.id)
        db.add_all([tech1, tech2, tech3])
        db.flush()

        tech1.skills = [services["oil_change"], services["brake_replacement"], services["full_service"]]
        tech2.skills = [services["tire_rotation"], services["diagnostics"], services["oil_change"]]
        tech3.skills = [services["oil_change"], services["brake_replacement"], services["diagnostics"]]

        # Bays ---------------------------------------------------------------
        db.add_all(
            [
                ServiceBay(name="Bay A", dealership_id=central.id),
                ServiceBay(name="Bay B", dealership_id=central.id),
                ServiceBay(name="Bay C", dealership_id=lakeside.id),
            ]
        )
        db.commit()
        print("Seeded:", "2 dealerships, 5 service types, 3 technicians, 3 bays, 2 customers.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
